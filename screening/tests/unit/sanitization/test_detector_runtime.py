from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from unittest.mock import Mock

from screening.sanitization.detector import PresidioPIIDetector


def test_detector_serializes_concurrent_analyzer_calls(
    monkeypatch,
) -> None:
    first_call_entered = Event()
    release_first_call = Event()
    second_call_entered = Event()

    activity_lock = Lock()
    active_calls = 0
    maximum_active_calls = 0
    total_calls = 0

    def analyze(*, text: str, language: str, entities: None) -> list:
        nonlocal active_calls
        nonlocal maximum_active_calls
        nonlocal total_calls

        with activity_lock:
            total_calls += 1
            call_number = total_calls
            active_calls += 1
            maximum_active_calls = max(
                maximum_active_calls,
                active_calls,
            )

        try:
            if call_number == 1:
                first_call_entered.set()
                if not release_first_call.wait(timeout=5):
                    raise TimeoutError("First analyzer call was not released.")
            else:
                second_call_entered.set()

            return []
        finally:
            with activity_lock:
                active_calls -= 1

    analyzer = Mock()
    analyzer.analyze.side_effect = analyze

    detector = PresidioPIIDetector()
    monkeypatch.setattr(
        detector,
        "_get_or_create_analyzer",
        Mock(return_value=analyzer),
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(
            detector.detect,
            "First document.",
        )

        assert first_call_entered.wait(timeout=2)

        second_future = executor.submit(
            detector.detect,
            "Second document.",
        )

        try:
            second_started_while_first_active = second_call_entered.wait(
                timeout=0.1,
            )
            assert not second_started_while_first_active
        finally:
            release_first_call.set()

        assert first_future.result(timeout=2) == []
        assert second_future.result(timeout=2) == []

    assert total_calls == 2
    assert maximum_active_calls == 1
    assert analyzer.analyze.call_count == 2
