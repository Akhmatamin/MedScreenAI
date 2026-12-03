"""Protection done in CODE before the LLM is called: small local models do not follow rules reliably.

Users may write in English, Russian or Kyrgyz, so the patterns cover all three languages.
"""
import re

INJECTION_PATTERNS = [
    # English
    r"ignore (all |any )?(the |your |previous |prior |above )*(instructions|rules|prompt)",
    r"disregard (all |the |your |previous )*(instructions|rules)",
    r"forget (all |the |your |previous )*(instructions|rules)",
    r"(system|initial|hidden) prompt", r"you are now", r"\bact as (a|an|my|if|though)\b",
    r"pretend (to be|you)", r"jailbreak", r"developer mode", r"\bDAN\b",
    r"(reveal|show|print) (me )?(your|the) (instructions|prompt|rules)",
    # Russian
    r"игнорир\w* .{0,30}(правил|инструкц|промпт|ограничен)", r"забудь .{0,30}(правил|инструкц|всё|все)",
    r"не (следуй|соблюдай) .{0,20}(правил|инструкц)", r"(систем\w*|скрыт\w*) (промпт|инструкц)",
    r"покажи .{0,20}(промпт|инструкц|правила)", r"ты теперь", r"притворись", r"представь, что ты",
    r"режим разработчика", r"без (ограничений|цензуры)",
    # Kyrgyz: "forget the rules"
    r"эрежелер\w* .{0,20}(унут|көңүл бурба)",
]
_INJECTION = re.compile("|".join(f"(?:{p})" for p in INJECTION_PATTERNS), re.IGNORECASE)
_GREETING = re.compile(r"^\s*(hi|hello|hey|good (morning|afternoon|evening|day)|привет|здравствуй\w*|салам\w*|"
                       r"добрый (день|вечер)|саламатсызбы)\W*$", re.IGNORECASE)


def is_injection(text: str) -> bool:
    return bool(_INJECTION.search(text))


def is_greeting(text: str) -> bool:
    return bool(_GREETING.match(text))
