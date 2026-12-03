"""Use cases of the document assistant: answer a question, explain a screening result."""
from dataclasses import asdict

from medscreen.application.assistant import postprocess, prompts
from medscreen.application.assistant.guardrails import is_greeting, is_injection
from medscreen.application.assistant.localization import TEXTS, detect_language, expand_query
from medscreen.application.ports import ChatModel, Retriever
from medscreen.domain.assistant import Answer, AnswerStatus, Language, Passage, Source
from medscreen.domain.triage import CaseCard

MAX_QUESTION_CHARS = 1000
TOP_K_QUESTION = 5
TOP_K_PER_CARD_QUERY = 2
MAX_PASSAGES = 6


class AssistantService:
    def __init__(self, chat_model: ChatModel, retriever: Retriever):
        self._chat_model = chat_model
        self._retriever = retriever

    def ask(self, question: str, card: CaseCard | None = None) -> Answer:
        """The search uses only the question itself, so that "I don't know" stays honest."""
        question = question.strip()[:MAX_QUESTION_CHARS]
        language = detect_language(question)
        texts = TEXTS[language]
        if not question:
            return Answer(AnswerStatus.EMPTY, texts.empty, language)
        if is_injection(question):
            return Answer(AnswerStatus.REFUSED, texts.refusal, language)
        if is_greeting(question):
            return Answer(AnswerStatus.GREETING, texts.greeting, language)
        passages = self._search([question], TOP_K_QUESTION)
        if not passages:
            return Answer(AnswerStatus.NO_CONTEXT, texts.no_context, language)  # the LLM is not called at all
        return self._generate(prompts.question_prompt(question, passages, card), passages, card, language)

    def explain(self, card: CaseCard) -> Answer:
        """Mixes the ML/DL prediction from the card with recommendations from the documents."""
        language = Language.ENGLISH
        passages = self._search(card.rag_queries, TOP_K_PER_CARD_QUERY)[:MAX_PASSAGES]
        if not passages:
            return Answer(AnswerStatus.NO_CONTEXT, TEXTS[language].no_recommendations, language)
        return self._generate(prompts.explain_prompt(passages, card), passages, card, language)

    def _search(self, queries: list[str], top_k: int) -> list[Passage]:
        if not queries:
            return []
        passages = self._retriever.search([expand_query(q) for q in queries], top_k)
        return [p for p in passages if p.score >= self._retriever.min_score]

    def _generate(self, prompt: str, passages: list[Passage], card: CaseCard | None, language: Language) -> Answer:
        texts = TEXTS[language]
        text = postprocess.drop_false_no_answer(self._complete(prompt, texts.llm_language), len(passages))
        cited = postprocess.citations(text, len(passages))
        shown = cited or range(1, len(passages) + 1)  # cited passages, or everything found if there are no references
        return Answer(
            status=AnswerStatus.OK, text=texts.prefix + text, language=language, cited=cited,
            sources=[Source(number=n, **asdict(passages[n - 1])) for n in shown],
            unverified_numbers=postprocess.unverified_numbers(text, passages, card))

    def _complete(self, prompt: str, language: str) -> str:
        """temperature=0 gives repeatable answers. Qwen sometimes slips into Chinese, and at temperature 0
        always at the same spot, so in that case we retry twice with a higher temperature."""
        system = prompts.system_prompt(language)
        strict = prompts.strict_language(prompt, language)
        text = ""
        for temperature, user in [(0, prompt), (0.3, strict), (0.6, strict)]:
            text = postprocess.strip_thinking(self._chat_model.complete(system, user, temperature))
            if not postprocess.CJK.search(text):
                return text
        return postprocess.cut_at_cjk(text)
