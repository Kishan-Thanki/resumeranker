from __future__ import annotations

from threading import Lock

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

from ._types import PIISpan

_ENGINE_NAME = "spacy"
_NLP_MODELS: dict[str, str] = {
    "en": "en_core_web_sm",
}

SUPPORTED_LANGUAGES = tuple(_NLP_MODELS)
DEFAULT_LANGUAGE = "en"


class PresidioPIIDetector:
    """Thread-safe PII detector backed by Presidio and spaCy.

    Lazily initializes and caches the analyzer on the first non-empty
    detection request.
    """

    def __init__(self, *, language: str = DEFAULT_LANGUAGE) -> None:
        if not isinstance(language, str):
            raise TypeError("Language must be a string.")

        if language not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported language: {language!r}.")

        self._language = language
        self._lock = Lock()
        self._analyzer: AnalyzerEngine | None = None

    def _get_or_create_analyzer(self) -> AnalyzerEngine:
        """Return the cached analyzer, creating it when necessary."""

        if self._analyzer is None:
            configuration = {
                "nlp_engine_name": _ENGINE_NAME,
                "models": [
                    {"lang_code": language, "model_name": model}
                    for language, model in _NLP_MODELS.items()
                ],
            }

            provider = NlpEngineProvider(nlp_configuration=configuration)
            nlp_engine = provider.create_engine()

            self._analyzer = AnalyzerEngine(
                nlp_engine=nlp_engine,
                supported_languages=list(SUPPORTED_LANGUAGES),
            )

        return self._analyzer

    def detect(self, text: str) -> list[PIISpan]:
        """Detect PII and return its character positions in the input text."""

        if not isinstance(text, str):
            raise TypeError("Text must be a string.")

        if not text.strip():
            return []

        with self._lock:
            analyzer = self._get_or_create_analyzer()

            raw_results = analyzer.analyze(
                text=text,
                language=self._language,
                entities=None,
            )

        return [
            PIISpan(
                entity_type=result.entity_type,
                start=result.start,
                end=result.end,
                score=result.score,
            )
            for result in raw_results
        ]


_DEFAULT_DETECTOR = PresidioPIIDetector()


def detect_pii(text: str) -> list[PIISpan]:
    """Detect PII using the shared default detector."""

    return _DEFAULT_DETECTOR.detect(text)
