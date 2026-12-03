"""Composition root: the only place that connects use cases with concrete implementations."""
from dataclasses import dataclass
from functools import cached_property

from medscreen.application.assess_risk import AssessDiabetesRisk
from medscreen.application.assistant.service import AssistantService
from medscreen.application.screen import RunScreening
from medscreen.config import Settings
from medscreen.infrastructure.dl.client import RetinaWorkerClient
from medscreen.infrastructure.ml.lightgbm_model import LightGBMDiabetesModel
from medscreen.infrastructure.rag import lmstudio
from medscreen.infrastructure.rag.index import DocumentIndex, NumpyRetriever


@dataclass(frozen=True)
class Assistant:
    service: AssistantService
    retriever: NumpyRetriever
    llm: str
    embed_model: str


class Container:
    def __init__(self, settings: Settings):
        self.settings = settings

    @cached_property
    def assess_risk(self) -> AssessDiabetesRisk:
        folder = self.settings.models_dir
        return AssessDiabetesRisk(LightGBMDiabetesModel(folder / "diabetes_lgbm.joblib", folder / "diabetes_meta.json"))

    @cached_property
    def retina(self) -> RetinaWorkerClient:
        folder = self.settings.models_dir
        return RetinaWorkerClient(folder / "retina_model.pt", folder / "retina_meta.json")

    @cached_property
    def screening(self) -> RunScreening:
        return RunScreening(self.assess_risk, self.retina)

    @cached_property
    def index(self) -> DocumentIndex:
        return DocumentIndex.load(self.settings.index_dir)

    @cached_property
    def _client(self):
        return lmstudio.connect(self.settings.lmstudio_url)

    def embedder(self) -> lmstudio.LMStudioEmbedder:
        _, name = lmstudio.detect_models(self._client, self.settings.llm, self.settings.embed)
        return lmstudio.LMStudioEmbedder(self._client, name)

    def assistant(self) -> Assistant:
        """Built for every request (cheap), so LM Studio can be started, stopped or given another model at any time.
        Raises AssistantUnavailable."""
        index = self.index
        llm, embed_model = lmstudio.detect_models(self._client, self.settings.llm, self.settings.embed)
        retriever = NumpyRetriever(index, lmstudio.LMStudioEmbedder(self._client, embed_model))
        return Assistant(AssistantService(lmstudio.LMStudioChatModel(self._client, llm), retriever),
                         retriever, llm, embed_model)
