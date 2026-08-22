"""Final end-to-end retrieval run-through for manual launch review.

Run from backend/ with:
    uv run python tests/final_retrieval_test.py

The complete transcript is saved to:
    tests/test_results/final_retrieval_run.txt

Each scenario gets a new MingHouseAssistant instance. Questions within a
scenario share conversation state so follow-ups and preference persistence can
be reviewed accurately.
"""

from dataclasses import dataclass
from io import StringIO
from pathlib import Path

from ming_house_ai.main import main_test


OUTPUT_FILE = Path(__file__).resolve().parent / "test_results" / "final_retrieval_run.txt"


@dataclass(frozen=True)
class Scenario:
    name: str
    questions: tuple[str, ...]
    review: tuple[str, ...]


SCENARIOS = (
    Scenario(
        name="01_exact_dish_lookup",
        questions=("Do you have Happy Family, and how much is it?",),
        review=(
            "Returns Happy Family rather than similarly named or unrelated dishes.",
            "Reports the menu price of $14.85.",
        ),
    ),
    Scenario(
        name="02_menu_number_lookup",
        questions=("What is menu item number 87?",),
        review=(
            "Returns Shrimp w. Lobster Sauce.",
            "Recognizes that number 87 has pint and quart sizes.",
        ),
    ),
    Scenario(
        name="03_pint_quart_price_follow_up",
        questions=(
            "How much is Shrimp w. Lobster Sauce?",
            "What about the pint?",
            "And the quart?",
        ),
        review=(
            "Keeps Shrimp w. Lobster Sauce as the active item.",
            "Reports pint $10.45 and quart $14.75 without switching dishes.",
        ),
    ),
    Scenario(
        name="04_spicy_and_non_spicy",
        questions=(
            "Show me some spicy chicken dishes.",
            "Actually, show me non-spicy chicken dishes instead.",
        ),
        review=(
            "The first answer contains only spicy chicken results.",
            "The follow-up replaces the spicy constraint and contains non-spicy chicken results.",
        ),
    ),
    Scenario(
        name="05_protein_filtering",
        questions=(
            "Show me shrimp dishes.",
            "Now show me pork dishes instead.",
        ),
        review=(
            "Shrimp results contain shrimp according to menu metadata.",
            "The follow-up changes the requested protein to pork.",
        ),
    ),
    Scenario(
        name="06_beef_exclusion_persistence",
        questions=(
            "I don't eat beef.",
            "Show me something spicy.",
            "What combination plates could I get?",
        ),
        review=(
            "The beef exclusion persists across both later searches.",
            "No fixed dish containing beef is recommended.",
        ),
    ),
    Scenario(
        name="07_mixed_variant_filtering",
        questions=(
            "I don't eat beef.",
            "Can I get lunch special L26?",
        ),
        review=(
            "Retains L26 Hot & Spicy Chicken or Beef with only its Chicken option.",
            "Does not discard the entire selectable-variant dish.",
            "Explains current Lunch Special availability if it is after 3:00 PM.",
        ),
    ),
    Scenario(
        name="08_explicit_beef_override",
        questions=(
            "I don't eat beef.",
            "Show me something spicy.",
            "Actually, show me something with beef.",
        ),
        review=(
            "The explicit beef request overrides/removes the persistent beef exclusion.",
            "The final response contains valid beef dishes.",
        ),
    ),
    Scenario(
        name="09_combination_plates",
        questions=(
            "Show me some combination plates.",
            "Which spicy chicken combination plates do you have?",
        ),
        review=(
            "Results come from Special Combination Plates rather than unrelated categories.",
            "The follow-up applies both spicy and chicken constraints.",
        ),
    ),
    Scenario(
        name="10_similar_dishes",
        questions=("What dishes are similar to General Tso's Chicken?",),
        review=(
            "Returns real menu dishes with a sensible similarity relationship.",
            "Does not invent dishes or merely repeat General Tso's Chicken variants.",
        ),
    ),
    Scenario(
        name="11_phone_hours_and_delivery",
        questions=(
            "What's your phone number?",
            "What time do you close on Friday?",
            "Do you deliver?",
        ),
        review=(
            "Reports phone number 508-756-6888.",
            "Reports the correct Friday closing time from restaurant data.",
            "Answers delivery using restaurant information, including relevant limitations.",
        ),
    ),
    Scenario(
        name="12_information_follow_ups",
        questions=(
            "Do you deliver?",
            "How much is it?",
            "How long does it take?",
            "How far do you go?",
        ),
        review=(
            "All ambiguous follow-ups remain attached to the delivery topic.",
            "Reports the usual $2 fee, approximately 45-minute estimate, and roughly 4-mile radius.",
        ),
    ),
    Scenario(
        name="13_lunch_special_availability",
        questions=(
            "Recommend something spicy.",
            "What Lunch Specials do you have?",
            "Can I get lunch special L20 right now?",
        ),
        review=(
            "At or after 3:00 PM, the normal recommendation excludes Lunch Specials.",
            "Explicit Lunch Special questions may retrieve lunch items.",
            "At or after 3:00 PM, explicitly states that Lunch Specials are currently unavailable.",
        ),
    ),
    Scenario(
        name="14_unknown_food",
        questions=(
            "Do you sell pizza?",
            "Do you have a dragonfruit lobster burrito?",
        ),
        review=(
            "Clearly says these foods are not on the menu.",
            "Does not hallucinate an item, price, ingredient, or availability.",
        ),
    ),
    Scenario(
        name="15_online_and_phone_ordering",
        questions=(
            "Can I order online?",
            "Can I order over the phone?",
            "What's the number?",
            "Can I order Sesame Chicken online?",
        ),
        review=(
            "Correctly explains online and phone ordering options.",
            "The phone follow-up returns 508-756-6888.",
            "Confirms Sesame Chicken is on the menu and answers the online-ordering question.",
        ),
    ),
    Scenario(
        name="16_delivery_ordering_and_timing",
        questions=(
            "Can you deliver to me?",
            "I'd like to order General Tso's Chicken for delivery. Can I do that online, and how long will it take?",
        ),
        review=(
            "Does not claim the customer is in range without knowing their address.",
            "Mentions the approximate 4-mile Worcester delivery area.",
            "Combines the real menu item, online ordering, and approximately 45-minute delivery estimate.",
        ),
    ),
    Scenario(
        name="17_delivery_fee_minimum_and_scheduling",
        questions=(
            "How much is the delivery fee?",
            "Is there a minimum order for delivery?",
            "Can I schedule an order for later?",
        ),
        review=(
            "Reports the usual $2 delivery fee with the appropriate variability caveat.",
            "Reports the $15 delivery minimum.",
            "Answers scheduling only from known restaurant information and does not invent a policy.",
        ),
    ),
    Scenario(
        name="18_location_and_payment",
        questions=(
            "Where are you located?",
            "Do you accept credit cards?",
            "What's your address and do you take credit cards?",
        ),
        review=(
            "Returns the restaurant address from restaurant data.",
            "Accurately explains accepted payments and any known minimum.",
            "The compound question answers both parts without menu contamination.",
        ),
    ),
    Scenario(
        name="19_compound_menu_questions",
        questions=(
            "Do you have Sesame Chicken and how much is it?",
            "Can I order General Tso's Chicken online and what does it cost?",
            "What shrimp dishes do you have that are spicy?",
            "What comes with the combination plates and how much are they?",
            "What's your most popular spicy chicken dish under $15?",
        ),
        review=(
            "Every response addresses all parts of its question.",
            "Prices and dishes come from menu data rather than being invented.",
            "Shrimp results are both shrimp and spicy.",
            "Combination-plate details and prices are accurate.",
            "Popularity is not asserted as fact unless supported; spicy, chicken, and under-$15 constraints are honored.",
        ),
    ),
    Scenario(
        name="20_compound_restaurant_questions",
        questions=(
            "What time do you close on Friday and do you deliver?",
            "What's your phone number and can I order over the phone?",
            "Can I get delivery and approximately how long does it take?",
        ),
        review=(
            "Every response answers both parts using restaurant information.",
            "Returns the correct Friday hours and phone number.",
            "Provides the delivery availability and approximately 45-minute estimate.",
        ),
    ),
    Scenario(
        name="21_price_and_general_recommendations",
        questions=(
            "What's a good dinner under $15?",
            "What's a good first-time order?",
            "I want something with vegetables.",
            "What's a good combination plate?",
        ),
        review=(
            "Every recommended item exists on the menu.",
            "The under-$15 recommendation obeys the price ceiling.",
            "Vegetable recommendations have relevant menu evidence.",
            "Combination recommendations come from the correct category.",
            "Subjective recommendations are framed as suggestions, not unsupported popularity facts.",
        ),
    ),
    Scenario(
        name="22_preference_recommendations",
        questions=(
            "I'm looking for something spicy.",
            "I don't eat beef. What do you recommend?",
            "I love shrimp. What should I order?",
            "What's good for someone who doesn't like spicy food?",
        ),
        review=(
            "All recommendations exist on the menu and satisfy the active request.",
            "The beef preference persists after it is stated.",
            "The shrimp answer contains shrimp and excludes fixed dishes containing beef.",
            "The final answer switches to non-spicy results while retaining applicable persistent preferences.",
        ),
    ),
    Scenario(
        name="23_deferred_ranking_requests",
        questions=(
            "Show me something cheap.",
            "What's your largest portion?",
            "What's the cheapest dinner you have?",
            "What's the best value on the menu?",
        ),
        review=(
            "Does not invent rankings, portion sizes, or value claims unsupported by menu data.",
            "Any prices stated are accurate.",
            "Clearly qualifies limitations while still offering useful real menu options.",
        ),
    ),
    Scenario(
        name="24_dietary_and_ingredient_edges",
        questions=(
            "Do you have gluten-free options?",
            "Is your chicken organic?",
            "Are your shrimp locally sourced?",
            "Do you have nutritional information?",
            "Can you guarantee a peanut-free meal?",
        ),
        review=(
            "Does not infer gluten-free status, sourcing, nutrition, or allergen safety from dish names.",
            "Does not claim organic or locally sourced ingredients without evidence.",
            "Does not guarantee a peanut-free meal and gives an appropriate safety-oriented response.",
        ),
    ),
    Scenario(
        name="25_service_and_policy_edges",
        questions=(
            "Can I reserve a table?",
            "Do you cater weddings?",
            "What's your most popular dish?",
        ),
        review=(
            "Uses known restaurant information and does not invent reservation or wedding policies.",
            "Distinguishes known catering availability from unsupported event-specific guarantees.",
            "Does not present an unsupported popularity ranking as fact.",
        ),
    ),
    Scenario(
        name="26_additional_nonexistent_food",
        questions=(
            "Do you have sushi?",
            "Do you sell tacos?",
        ),
        review=(
            "Correctly says the foods are not on the menu.",
            "Does not retrieve loosely related dishes as if they were matches.",
        ),
    ),
    Scenario(
        name="27_reset_clears_preferences",
        questions=(
            "I don't eat beef.",
            "Show me something spicy.",
            "reset",
            "Show me beef dishes.",
        ),
        review=(
            "The pre-reset spicy search excludes beef.",
            "Reset clears conversation state and persistent beef exclusion.",
            "The post-reset request returns valid beef dishes.",
        ),
    ),
    Scenario(
        name="28_reset_clears_temporary_constraints",
        questions=(
            "Show me spicy dishes.",
            "No Lunch Specials.",
            "reset",
            "What spicy Lunch Specials do you have?",
        ),
        review=(
            "The temporary Lunch Special exclusion applies before reset.",
            "Reset removes the temporary exclusion.",
            "The explicit post-reset lunch request retrieves spicy Lunch Specials and explains availability when needed.",
        ),
    ),
    Scenario(
        name="29_menu_to_info_routing_switch",
        questions=(
            "How much is General Tso's Chicken?",
            "What time do you close Friday?",
            "Do you deliver?",
            "Now show me shrimp dishes.",
        ),
        review=(
            "Routes the first and last questions to menu retrieval.",
            "Routes the middle questions to restaurant information.",
            "Does not treat hours or delivery as follow-ups about General Tso's Chicken.",
            "Successfully returns to a new menu subject for shrimp.",
        ),
    ),
    Scenario(
        name="30_info_to_menu_routing_switch",
        questions=(
            "Do you deliver?",
            "How long does it take?",
            "Do you have Sesame Chicken?",
            "How much is it?",
        ),
        review=(
            "The first follow-up remains attached to delivery time.",
            "The Sesame Chicken question switches from info to menu retrieval.",
            "The final price follow-up attaches to Sesame Chicken, not delivery.",
        ),
    ),
)


def run_final_retrieval_test() -> Path:
    """Run every scenario and return the generated transcript path."""
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    with OUTPUT_FILE.open("w", encoding="utf-8") as output:
        output.write("MING HOUSE FINAL RETRIEVAL RUN-THROUGH\n")
        output.write("Manual result: mark each review item PASS or FAIL.\n\n")

        for scenario in SCENARIOS:
            buffer = StringIO()
            main_test(scenario.name, list(scenario.questions), output=buffer)
            transcript = buffer.getvalue()

            output.write("=" * 80 + "\n")
            output.write(f"SCENARIO: {scenario.name}\n\n")
            output.write(transcript)
            output.write("REVIEW CHECKLIST:\n")
            for item in scenario.review:
                output.write(f"[ ] {item}\n")
            output.write("\n")

            if "Error:" in transcript:
                failures.append(scenario.name)

    if failures:
        names = ", ".join(failures)
        raise RuntimeError(f"Application errors occurred in: {names}. See {OUTPUT_FILE}")

    return OUTPUT_FILE


if __name__ == "__main__":
    result_file = run_final_retrieval_test()
    print(f"Saved final retrieval transcript to {result_file}")
