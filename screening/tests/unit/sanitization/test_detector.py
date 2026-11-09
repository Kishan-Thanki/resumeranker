from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import cast
from unittest.mock import Mock

import pytest

import screening.sanitization.detector as detector_module
from screening.sanitization._types import PIISpan
from screening.sanitization.detector import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    PresidioPIIDetector,
    detect_pii,
)


@dataclass(frozen=True, slots=True)
class FakeAnalyzerResult:
    entity_type: str
    start: int
    end: int
    score: float


class FakeAnalyzer:
    def __init__(
        self,
        results: list[FakeAnalyzerResult] | None = None,
    ) -> None:
        self.results = results if results is not None else []
        self.calls: list[tuple[str, str, list[str] | None]] = []

    def analyze(
        self,
        *,
        text: str,
        language: str,
        entities: list[str] | None,
    ) -> list[FakeAnalyzerResult]:
        self.calls.append((text, language, entities))
        return self.results


def _install_fake_analyzer(
    monkeypatch: pytest.MonkeyPatch,
    *,
    results: list[FakeAnalyzerResult] | None = None,
) -> tuple[Mock, Mock, FakeAnalyzer]:
    nlp_engine = object()
    provider = Mock()
    provider.create_engine.return_value = nlp_engine

    provider_factory = Mock(return_value=provider)
    analyzer = FakeAnalyzer(results)
    analyzer_factory = Mock(return_value=analyzer)

    monkeypatch.setattr(
        detector_module,
        "NlpEngineProvider",
        provider_factory,
    )
    monkeypatch.setattr(
        detector_module,
        "AnalyzerEngine",
        analyzer_factory,
    )

    return provider_factory, analyzer_factory, analyzer


def test_detector_uses_default_language() -> None:
    detector = PresidioPIIDetector()

    assert detector._language == DEFAULT_LANGUAGE
    assert DEFAULT_LANGUAGE in SUPPORTED_LANGUAGES


def test_detector_accepts_explicit_supported_language() -> None:
    language = SUPPORTED_LANGUAGES[0]

    detector = PresidioPIIDetector(language=language)

    assert detector._language == language


def test_detector_rejects_non_string_language() -> None:
    with pytest.raises(TypeError, match="Language must be a string"):
        PresidioPIIDetector(language=cast(str, 123))


def test_detector_rejects_unsupported_language() -> None:
    with pytest.raises(ValueError, match="Unsupported language"):
        PresidioPIIDetector(language="unsupported")


def test_detect_rejects_non_string_input() -> None:
    detector = PresidioPIIDetector()

    with pytest.raises(TypeError, match="Text must be a string"):
        detector.detect(cast(str, 123))


def test_detect_returns_empty_list_for_blank_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_factory, analyzer_factory, _ = _install_fake_analyzer(
        monkeypatch,
    )
    detector = PresidioPIIDetector()

    assert detector.detect("") == []
    assert detector.detect("   \n\t") == []

    provider_factory.assert_not_called()
    analyzer_factory.assert_not_called()


def test_detect_initializes_analyzer_lazily(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_factory, analyzer_factory, analyzer = (
        _install_fake_analyzer(monkeypatch)
    )
    detector = PresidioPIIDetector()

    provider_factory.assert_not_called()
    analyzer_factory.assert_not_called()

    assert detector.detect("Candidate contact information.") == []

    provider_factory.assert_called_once()
    analyzer_factory.assert_called_once()
    assert len(analyzer.calls) == 1


def test_detect_configures_nlp_engine_and_supported_languages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_factory, analyzer_factory, _ = _install_fake_analyzer(
        monkeypatch,
    )
    detector = PresidioPIIDetector()

    detector.detect("Some document text.")

    provider_factory.assert_called_once_with(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [
                {
                    "lang_code": "en",
                    "model_name": "en_core_web_sm",
                },
            ],
        },
    )

    provider = provider_factory.return_value
    analyzer_factory.assert_called_once_with(
        nlp_engine=provider.create_engine.return_value,
        supported_languages=list(SUPPORTED_LANGUAGES),
    )

    provider.create_engine.assert_called_once_with()


def test_detect_passes_text_language_and_entities(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, _, analyzer = _install_fake_analyzer(monkeypatch)
    detector = PresidioPIIDetector()

    text = "Candidate email: person@example.com"
    detector.detect(text)

    assert analyzer.calls == [
        (text, DEFAULT_LANGUAGE, None),
    ]


def test_detect_converts_analyzer_results_to_pii_spans(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    analyzer_results = [
        FakeAnalyzerResult("PERSON", 0, 13, 0.98),
        FakeAnalyzerResult("EMAIL_ADDRESS", 22, 41, 0.91),
    ]

    _install_fake_analyzer(
        monkeypatch,
        results=analyzer_results,
    )
    detector = PresidioPIIDetector()

    result = detector.detect(
        "Kishan Thanki contact: person@example.com",
    )

    assert result == [
        PIISpan("PERSON", 0, 13, 0.98),
        PIISpan("EMAIL_ADDRESS", 22, 41, 0.91),
    ]


def test_detect_reuses_cached_analyzer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_factory, analyzer_factory, analyzer = (
        _install_fake_analyzer(monkeypatch)
    )
    detector = PresidioPIIDetector()

    assert detector.detect("First document.") == []
    assert detector.detect("Second document.") == []

    provider_factory.assert_called_once()
    analyzer_factory.assert_called_once()
    assert len(analyzer.calls) == 2


def test_detect_initializes_analyzer_once_across_threads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_factory, analyzer_factory, analyzer = (
        _install_fake_analyzer(monkeypatch)
    )
    detector = PresidioPIIDetector()

    texts = [
        f"Document number {index}."
        for index in range(20)
    ]

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(detector.detect, texts))

    assert results == [[] for _ in texts]
    provider_factory.assert_called_once()
    analyzer_factory.assert_called_once()
    assert len(analyzer.calls) == len(texts)


def test_module_level_detect_pii_uses_default_detector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = [
        PIISpan("PERSON", 0, 6, 0.99),
    ]

    fake_detector = Mock()
    fake_detector.detect.return_value = expected

    monkeypatch.setattr(
        detector_module,
        "_DEFAULT_DETECTOR",
        fake_detector,
    )

    result = detect_pii("Kishan")

    assert result == expected
    fake_detector.detect.assert_called_once_with("Kishan")


def test_module_level_detect_pii_rejects_non_string_input() -> None:
    with pytest.raises(TypeError, match="Text must be a string"):
        detect_pii(cast(str, 123))
