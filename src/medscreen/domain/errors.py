"""Errors the application can report. The API layer maps each one to an HTTP status."""


class MedScreenError(Exception):
    """Base class: `message` is safe to show to the user."""

    def __init__(self, message: str, details: list[str] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or []


class InvalidQuestionnaire(MedScreenError):
    """The questionnaire is missing or contains impossible values."""


class InvalidImage(MedScreenError):
    """The uploaded file cannot be read as an image."""


class RetinaModelUnavailable(MedScreenError):
    """The retina model process crashed or failed."""


class AssistantUnavailable(MedScreenError):
    """LM Studio is down, a model is missing, or the document index does not match."""
