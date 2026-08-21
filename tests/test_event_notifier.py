import pytest

from infrastructure.event_notifier_http import EventNotifierHttp


@pytest.fixture
def captured(monkeypatch):
    payloads: list[dict] = []
    monkeypatch.setattr(EventNotifierHttp, "_send", lambda self, payload: payloads.append(payload))
    return payloads


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_plate_is_reported_as_absent(captured, blank):
    notifier = EventNotifierHttp()

    notifier.notify_vehicle_entered(blank)
    notifier.notify_vehicle_exited(blank)
    notifier.notify_spot_occupied("A", blank, 0.9)
    notifier.notify_spot_released("A", blank)

    assert [payload["plate"] for payload in captured] == [None, None, None, None]


def test_a_real_plate_passes_through_untouched(captured):
    EventNotifierHttp().notify_spot_occupied("A", "FVQ3G17", 0.9)

    assert captured[0]["plate"] == "FVQ3G17"


def test_surrounding_whitespace_is_trimmed(captured):
    EventNotifierHttp().notify_spot_occupied("A", " FVQ3G17 ", 0.9)

    assert captured[0]["plate"] == "FVQ3G17"
