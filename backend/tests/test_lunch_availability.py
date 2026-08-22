from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from ming_house_ai.MenuConstraints import MenuConstraints
from ming_house_ai.assistant import MingHouseAssistant


@pytest.fixture
def assistant() -> MingHouseAssistant:
    return MingHouseAssistant.__new__(MingHouseAssistant)


@pytest.mark.parametrize(
    ("constraints", "expected"),
    [
        (MenuConstraints(category="Lunch Special"), True),
        (MenuConstraints(category="lunch specials"), True),
        (MenuConstraints(menu_number="L20"), True),
        (MenuConstraints(menu_number="l20"), True),
        (MenuConstraints(menu_number="L 20"), True),
        (MenuConstraints(menu_number="C17"), False),
        (MenuConstraints(menu_number="D1"), False),
        (None, False),
    ],
)
def test_explicit_lunch_request_detection(
    assistant: MingHouseAssistant,
    constraints: MenuConstraints | None,
    expected: bool,
) -> None:
    assert assistant.explicitly_requests_lunch(constraints) is expected


@pytest.mark.parametrize(
    ("hour", "minute", "lunch_is_kept"),
    [
        (14, 59, True),
        (15, 0, False),
        (15, 1, False),
    ],
)
def test_lunch_availability_boundary(
    assistant: MingHouseAssistant,
    monkeypatch: pytest.MonkeyPatch,
    hour: int,
    minute: int,
    lunch_is_kept: bool,
) -> None:
    restaurant_time = datetime(
        2026,
        8,
        22,
        hour,
        minute,
        tzinfo=ZoneInfo("America/New_York"),
    )
    monkeypatch.setattr(
        assistant,
        "get_restaurant_time",
        lambda: restaurant_time,
    )

    results = [
        {"metadata": {"number": "L20", "category": "Lunch Special"}},
        {"metadata": {"number": "C17", "category": "Special Combination Plates"}},
    ]

    filtered = assistant.apply_availability_rules(results)
    returned_numbers = {
        result["metadata"]["number"]
        for result in filtered
    }

    assert ("L20" in returned_numbers) is lunch_is_kept
    assert "C17" in returned_numbers


def test_explicit_lunch_number_bypasses_time_filter(
    assistant: MingHouseAssistant,
) -> None:
    constraints = MenuConstraints(menu_number="L20")

    assert assistant.should_filter_unavailable(constraints) is False
