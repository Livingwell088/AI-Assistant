import pytest

from ming_house_ai.MenuConstraints import MenuConstraints
from ming_house_ai.assistant import MingHouseAssistant


@pytest.fixture
def assistant() -> MingHouseAssistant:
    instance = MingHouseAssistant.__new__(MingHouseAssistant)
    instance.history = []
    instance.active_menu_subject = None
    return instance


def test_delivery_minimum_keeps_minimum_order_topic(
    assistant: MingHouseAssistant,
) -> None:
    topics = assistant.get_explicit_info_topics(
        "Is there a minimum order for delivery?"
    )
    info_results = [
        {
            "score": 0.7,
            "metadata": {"topic": "minimum_order"},
            "text": "The delivery minimum is $15.00.",
        },
        {
            "score": 0.6,
            "metadata": {"topic": "delivery"},
            "text": "Delivery is available within approximately 4 miles.",
        },
    ]

    _, filtered_info = assistant.filter_context(
        [],
        info_results,
        explicit_info_topics=topics,
    )

    assert {result["metadata"]["topic"] for result in filtered_info} == {
        "delivery",
        "minimum_order",
    }


def test_context_filtering_does_not_write_debug_output(
    assistant: MingHouseAssistant,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assistant.filter_context(
        [{"score": 0.7, "metadata": {}, "text": "Menu item"}],
        [{"score": 0.7, "metadata": {}, "text": "Restaurant info"}],
    )

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_spicy_shrimp_is_a_new_broad_search(
    assistant: MingHouseAssistant,
) -> None:
    constraints = MenuConstraints(protein="shrimp", spicy=True)

    assert assistant.starts_new_broad_menu_search(
        "What shrimp dishes do you have that are spicy?",
        constraints,
    )


def test_constraint_only_follow_up_is_not_forced_to_new_search(
    assistant: MingHouseAssistant,
) -> None:
    constraints = MenuConstraints(spicy=True)

    assert not assistant.starts_new_broad_menu_search(
        "Show me something spicy.",
        constraints,
    )


@pytest.mark.parametrize(
    ("question", "required", "forbidden"),
    [
        (
            "Can you deliver to me?",
            "can't confirm whether your address",
            "yes, ming house delivers to you",
        ),
        (
            "Can I schedule an order for later?",
            "please call ming house to arrange one",
            "i'm not sure",
        ),
        (
            "Do you have gluten-free options?",
            "does not identify any items as gluten-free",
            "you might consider",
        ),
        (
            "Can I reserve a table?",
            "does not specify whether table reservations are accepted",
            "so you can reserve",
        ),
        (
            "What's your most popular dish?",
            "does not provide popularity or sales-ranking data",
            "popular items include",
        ),
        (
            "Show me something cheap.",
            "what price range do you have in mind",
            "menu information unavailable",
        ),
        (
            "What's your largest portion?",
            "quart is the larger option",
            "the largest portions available",
        ),
    ],
)
def test_deterministic_policy_answers(
    assistant: MingHouseAssistant,
    question: str,
    required: str,
    forbidden: str,
) -> None:
    answer = assistant.answer_deterministic_policy_question(question)

    assert answer is not None
    normalized = answer.lower()
    assert required in normalized
    assert forbidden not in normalized


def test_named_dish_stays_active_when_multiple_versions_are_retrieved(
    assistant: MingHouseAssistant,
) -> None:
    constraints = MenuConstraints(dish_name="Sesame Chicken")
    results = [
        {"metadata": {"number": "S7", "name": "Sesame Chicken"}},
        {"metadata": {"number": "C16", "name": "Sesame Chicken"}},
    ]

    assistant.preserve_explicit_dish_subject(constraints, results)

    assert assistant.active_menu_subject == "Sesame Chicken"
