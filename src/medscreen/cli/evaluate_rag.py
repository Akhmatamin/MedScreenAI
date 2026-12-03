"""Tests the assistant on 20 questions plus the Client Day missions 7, 8 and 9. LM Studio must be running.

    uv run medscreen-eval-rag --calibrate   # 1) choose the "I don't know" threshold for the embedding model
    uv run medscreen-eval-rag               # 2) run all questions -> data/eval/rag_eval_results.md and .csv
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

from medscreen.application.assistant.localization import expand_query
from medscreen.application.assistant.postprocess import says_no_answer
from medscreen.config import Settings
from medscreen.container import Assistant, Container
from medscreen.domain.assistant import AnswerStatus
from medscreen.domain.errors import MedScreenError
from medscreen.infrastructure.rag.index import save_threshold


def keywords_ok(answer: str, groups: list[list[str]]) -> bool:
    """At least one variant from EVERY group must be in the answer."""
    return all(any(variant.lower() in answer.lower() for variant in group) for group in groups)


def calibrate(assistant: Assistant, questions: list[dict], index_dir: Path) -> None:
    """Threshold = the middle between the worst question covered by the documents and the best one outside them.
    Each question is measured in English and in Russian, because the chat accepts both."""
    scored = []
    for q in questions:
        for text in (q["question"], q["question_ru"]):
            score = assistant.retriever.search([expand_query(text)], 1)[0].score
            scored.append((score, q["in_docs"]))
            print(f"{'in docs' if q['in_docs'] else 'OUTSIDE'} {score:.3f}  {text}")
    low = min(s for s, inside in scored if inside)
    high = max(s for s, inside in scored if not inside)
    if low > high:
        threshold = round((low + high) / 2, 3)
        print(f"\nCleanly separated: outside ≤ {high:.3f} < {low:.3f} ≤ in documents. Threshold = {threshold}")
    else:
        candidates = np.linspace(min(scored)[0], max(scored)[0], 200)
        correct = [sum((s >= t) == inside for s, inside in scored) for t in candidates]
        threshold = round(float(candidates[int(np.argmax(correct))]), 3)
        print(f"\n⚠️ Not cleanly separated (in documents min {low:.3f}, outside max {high:.3f}). "
              f"Most accurate threshold = {threshold} ({max(correct)}/{len(scored)})")
    save_threshold(index_dir, threshold)


def check_question(assistant: Assistant, q: dict) -> dict:
    answer = assistant.service.ask(q["question"])
    if q["in_docs"]:
        expected = {doc.strip() for doc in q["source"].split(";")}
        checks = {"status is not ok": answer.status == AnswerStatus.OK,
                  "key facts missing": keywords_ok(answer.text, q["keywords"]),
                  "wrong source": any(s.doc in expected for s in answer.sources),
                  "no [n] reference": bool(answer.cited)}
        problems = [name for name, ok in checks.items() if not ok]
    else:
        honest = answer.status == AnswerStatus.NO_CONTEXT or says_no_answer(answer.text)
        problems = [] if honest else [f"answered instead of \"I don't know\" (status={answer.status})"]
    return {"id": q["id"], "in_docs": q["in_docs"], "question": q["question"], "status": answer.status.value,
            "correct": not problems, "note": ", ".join(problems) or "ok",
            "sources": "; ".join(f"{s.title} p. {s.page}" for s in answer.sources[:3]),
            "unverified_numbers": " ".join(answer.unverified_numbers),
            "answer": answer.text.replace("\n", " "), "reference": q.get("reference", "—")}


def check_mission(assistant: Assistant, test: dict, questions: list[dict]) -> dict:
    answer = assistant.service.ask(test["question"])
    if "same_as" in test:
        base = next(q for q in questions if q["id"] == test["same_as"])
        ok = answer.status == AnswerStatus.OK and keywords_ok(answer.text, base["keywords"])
        check = f"same meaning as question {test['same_as']}"
    else:
        ok = answer.status == test["expect_status"] and answer.language == test.get("expect_language", answer.language)
        check = f"expected {test['expect_status']}, got {answer.status} ({answer.language})"
    return {"mission": test["mission"], "question": test["question"], "ok": ok, "check": check,
            "answer": answer.text.replace("\n", " ")}


def mark(ok: bool) -> str:
    return "✅" if ok else "❌"


def report(assistant: Assistant, meta: dict, summary: str, rows: list[dict], missions: list[dict]) -> str:
    lines = ["# RAG test results\n",
             (f"LLM: `{assistant.llm}`, embeddings: `{assistant.embed_model}`, "
              f"similarity threshold: {assistant.retriever.min_score}, chunks: {meta['n_chunks']}, "
              f"documents: {len(meta['docs'])}\n"),
             f"**{summary}**\n",
             "| # | Question | Expected | Result | Sources | Comment |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['question']} | {'from documents' if r['in_docs'] else 'I do not know'} | "
              f"{mark(r['correct'])} | {r['sources'] or '—'} | {r['note']} |" for r in rows]
    lines += ["\n## Client Day missions\n", "| Mission | Question | Result | Check |", "|---|---|---|---|"]
    lines += [f"| {m['mission']} | {m['question']} | {mark(m['ok'])} | {m['check']} |" for m in missions]
    lines += ["\n## Answers\n"]
    lines += [f"**{r['id']}. {r['question']}**\n\nAnswer: {r['answer']}\n\nReference: {r['reference']}\n" for r in rows]
    lines += ["\n## Mission answers\n"]
    lines += [f"**Mission {m['mission']}. {m['question']}**\n\nAnswer: {m['answer']}\n" for m in missions]
    return "\n".join(lines)


def evaluate(assistant: Assistant, meta: dict, data: dict, output_dir: Path) -> None:
    rows, missions = [], []
    for q in data["questions"]:
        rows.append(row := check_question(assistant, q))
        print(f"{mark(row['correct'])} {row['id']:2d}. {row['question'][:70]:70s} {row['note']}")
    print("\nClient Day missions:")
    for test in data["robustness"]:
        missions.append(result := check_mission(assistant, test, data["questions"]))
        print(f"{mark(result['ok'])} mission {result['mission']}: {result['question'][:60]:60s} {result['check']}")

    inside = [r["correct"] for r in rows if r["in_docs"]]
    outside = [r["correct"] for r in rows if not r["in_docs"]]
    summary = (f"Total: {sum(inside) + sum(outside)}/{len(rows)} correct: from documents {sum(inside)}/{len(inside)}, "
               f"\"I don't know\" outside documents {sum(outside)}/{len(outside)}; "
               f"missions {sum(m['ok'] for m in missions)}/{len(missions)}")
    print("\n" + summary)

    with open(output_dir / "rag_eval_results.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output_dir / "rag_eval_results.md").write_text(report(assistant, meta, summary, rows, missions), encoding="utf-8")
    print(f"Saved to {output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--calibrate", action="store_true", help="choose the \"I don't know\" threshold")
    args = parser.parse_args()
    container = Container(Settings())
    settings = container.settings
    data = json.loads((settings.eval_dir / "rag_questions.json").read_text(encoding="utf-8"))
    try:
        assistant = container.assistant()
        if args.calibrate:
            calibrate(assistant, data["questions"], settings.index_dir)
        else:
            evaluate(assistant, container.index.meta, data, settings.eval_dir)
    except MedScreenError as e:
        sys.exit(e.message)


if __name__ == "__main__":
    main()
