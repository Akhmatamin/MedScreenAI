"""Use case: questionnaire -> diabetes risk with an explanation."""
from medscreen.application.ports import DiabetesModel
from medscreen.domain.errors import InvalidQuestionnaire
from medscreen.domain.questionnaire import Questionnaire
from medscreen.domain.risk import RiskAssessment, RiskFactor, WhatIf
from medscreen.domain.risk_factors import CHANGEABLE, NAMES, Features, encode, is_risk, possible_changes, value_text

TOP_FACTORS = 3
MIN_RISK_DROP = 0.005  # smaller improvements are noise and are not shown


class AssessDiabetesRisk:
    def __init__(self, model: DiabetesModel):
        self._model = model

    def execute(self, questionnaire: Questionnaire) -> RiskAssessment:
        errors = questionnaire.validation_errors()
        if errors:
            raise InvalidQuestionnaire("Please check the questionnaire.", errors)
        features = encode(questionnaire)
        risk = self._model.probability(features)
        return RiskAssessment(
            risk=round(risk, 3), level=self._model.thresholds.level(risk), base_rate=self._model.base_rate,
            times_average=round(risk / self._model.base_rate, 1), features=features,
            top_factors=self._top_factors(features), what_if=self._what_if(features, risk))

    def _top_factors(self, features: Features) -> list[RiskFactor]:
        """Features that push the risk UP the most for this particular person."""
        ranked = sorted(self._model.contributions(features).items(), key=lambda item: -item[1])
        return [RiskFactor(feature=name, name=NAMES[name], value=features[name],
                           value_text=value_text(name, features[name]), impact=round(impact, 3),
                           changeable=name in CHANGEABLE)
                for name, impact in ranked if impact > 0 and is_risk(name, features[name])][:TOP_FACTORS]

    def _what_if(self, features: Features, risk: float) -> list[WhatIf]:
        """How the risk changes if the person changes what can be changed. Only real improvements."""
        changes = possible_changes(features)
        if len(changes) > 1:
            changes["all of the above"] = {k: v for change in changes.values() for k, v in change.items()}
        results = [(label, self._model.probability({**features, **change})) for label, change in changes.items()]
        return [WhatIf(label, round(risk, 3), round(after, 3))
                for label, after in sorted(results, key=lambda r: r[1]) if after < risk - MIN_RISK_DROP]
