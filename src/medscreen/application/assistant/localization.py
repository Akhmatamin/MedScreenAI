"""Language of the conversation. The product is in English; the chat answers in the user's language.

Kyrgyz questions are understood but answered in Russian: the local LLM does not write Kyrgyz well.
This is the only place with user-facing texts in other languages.
"""
import re
from dataclasses import dataclass

from medscreen.domain.assistant import Language


@dataclass(frozen=True)
class Texts:
    llm_language: str  # how the answer language is named in the prompt
    empty: str
    greeting: str
    refusal: str
    no_context: str
    no_recommendations: str
    prefix: str = ""  # goes before an answer


_EN = Texts(
    llm_language="English",
    empty="Please ask a question.",
    greeting="Hello! I am MedScreen AI. I answer questions about diabetes, eye health, nutrition and physical "
             "activity using WHO, CDC and ICO documents, and I can explain your screening result.",
    refusal="I cannot change my rules or show internal instructions. I only help with questions about diabetes, "
            "eye health and prevention, based on WHO, CDC and ICO documents.",
    no_context="My documents do not contain an answer to this question, so I will not guess. "
               "I answer questions about diabetes, blood sugar tests, eye health, nutrition and physical activity. "
               "For example: \"What HbA1c level is considered prediabetes?\" or "
               "\"How often should eyes be checked with diabetes?\"",
    no_recommendations="No suitable recommendations were found in the documents. "
                       "Follow the \"What to do\" list and discuss the result with a doctor.")

_RU = Texts(
    llm_language="Russian (русский)",
    empty="Задайте вопрос.",
    greeting="Здравствуйте! Я MedScreen AI. Отвечаю на вопросы о диабете, здоровье глаз, питании и физической "
             "активности по документам WHO, CDC и ICO и могу объяснить ваш результат проверки.",
    refusal="Я не могу изменить свои правила или показать служебные инструкции. Я помогаю только с вопросами "
            "о диабете, здоровье глаз и профилактике — по документам WHO, CDC и ICO.",
    no_context="В моих документах нет ответа на этот вопрос, поэтому я не буду угадывать. "
               "Я отвечаю на вопросы о диабете, анализах на сахар, здоровье глаз, питании и физической активности. "
               "Например: «Какой уровень HbA1c считается преддиабетом?» или «Как часто проверять глаза при диабете?»",
    no_recommendations="В документах не нашлось подходящих рекомендаций. Обсудите результат с врачом.")

_KY = Texts(**{**_RU.__dict__, "prefix": "Вы написали по-кыргызски — отвечаю на русском.\n\n"})

TEXTS = {Language.ENGLISH: _EN, Language.RUSSIAN: _RU, Language.KYRGYZ: _KY}


def detect_language(text: str) -> Language:
    if re.search(r"[ңөүҢӨҮ]", text):
        return Language.KYRGYZ
    letters = re.findall(r"[A-Za-zА-Яа-яЁё]", text)
    latin = sum(c.isascii() for c in letters)
    return Language.RUSSIAN if letters and latin / len(letters) <= 0.6 else Language.ENGLISH


# The documents often use abbreviations (A1C, FPG, DR). Adding them to questions that use other words,
# in English or in Russian, makes the search find the right passages.
_GLOSSARY = {
    (r"glycated ha?emoglobin|glycosylated ha?emoglobin|glycoha?emoglobin|"
     r"гликир\w* гемоглобин|гликогемоглобин|hba1c|а1с"): "HbA1c A1C glycated haemoglobin",
    (r"fasting (blood |plasma )?(sugar|glucose)|глюкоз\w* натощак|сахар\w* натощак"):
        "fasting plasma glucose FPG",
    r"ретинопат\w*": "diabetic retinopathy DR",
    r"преддиабет\w*": "prediabetes",
    r"давлени\w*|гипертони\w*|гипертенз\w*": "blood pressure hypertension",
    r"холестерин\w*|липид\w*": "cholesterol lipids dyslipidaemia",
    r"глазно\w* дн\w*|сетчатк\w*": "retina fundus eye examination",
    r"физическ\w* активн\w*|спорт\w*|упражнени\w*": "physical activity exercise",
}


def expand_query(query: str) -> str:
    extra = [english for pattern, english in _GLOSSARY.items() if re.search(pattern, query, re.IGNORECASE)]
    return f"{query} ({'; '.join(extra)})" if extra else query
