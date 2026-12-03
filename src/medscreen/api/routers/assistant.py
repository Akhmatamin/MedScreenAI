from fastapi import APIRouter

from medscreen.api.dependencies import ContainerDep
from medscreen.api.errors import ERROR_RESPONSES
from medscreen.api.schemas import AnswerOut, AssistantStatusOut, ChatIn, ExplainIn
from medscreen.domain.errors import AssistantUnavailable

router = APIRouter(prefix="/rag", tags=["assistant"], responses=ERROR_RESPONSES)


@router.get("/status")
def status(container: ContainerDep) -> AssistantStatusOut:
    """Is LM Studio running with the right models? The rest of the API works without it."""
    try:
        assistant = container.assistant()
    except AssistantUnavailable as e:
        return AssistantStatusOut(available=False, message=e.message)
    return AssistantStatusOut(available=True, llm=assistant.llm, embed_model=assistant.embed_model)


@router.post("/chat")
def chat(body: ChatIn, container: ContainerDep) -> AnswerOut:
    """A question to the documents. The card is optional context about the user."""
    card = body.card.to_domain() if body.card else None
    return AnswerOut.model_validate(container.assistant().service.ask(body.question, card))


@router.post("/explain")
def explain(body: ExplainIn, container: ContainerDep) -> AnswerOut:
    """Explains a screening result using the documents."""
    return AnswerOut.model_validate(container.assistant().service.explain(body.card.to_domain()))
