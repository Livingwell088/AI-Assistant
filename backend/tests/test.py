
from contextlib import redirect_stdout

from ming_house_ai.main import main_test
from pathlib import Path

OUTPUT_DIR = Path("test_results")
OUTPUT_DIR.mkdir(exist_ok=True)


# def run_test(name, questions):
#     output_file = OUTPUT_DIR / f"{name}.txt"

#     with output_file.open("w", encoding="utf-8") as f:

#         print(f"Running {name}...", file=f)
#         print(file=f)

#         main_test(questions, output=f)

#     print(f"✓ Saved {output_file}")

def run_test(name, questions):
    output_file = OUTPUT_DIR / f"{name}.txt"

    with output_file.open("w", encoding="utf-8") as f:
        with redirect_stdout(f):
            print(f"Running {name}...\n")

            main_test(name, questions)

    print(f"Saved {output_file}")


def test_repeatable():

    # print("Running repeatable test... \n")

    questions = [
        "Do you have General Tso's Chicken?",
        "What shrimp dishes do you have?",
        "What time do you close on Friday?",
        "Can I order over the phone?",
        "Can I order Sesame Chicken online?",
        "I'm looking for something spicy. What do you recommend?",
        "Do you sell pizza?",
        "What's your phone number?",
        "Can you deliver to me?",
        "I'd like to order General Tso's Chicken for delivery. Can I do that online, and how long will it take?"
    ]


    # main_test(questions)
    # print()
    run_test("repeatable_test", questions)


def test_conversation_memory():
    # print("Running conversation memory test... \n")
    questions = [
        "How much is Shrimp w. Lobster Sauce?",
        "What about the pint?",
        "And the quart?",
        "Is it spicy?",
        "What comes with it?",
    ]

    # main_test(questions)
    # print()
    run_test("conversation_memory", questions)


def test_conversation_memory_info():

    questions = [
        "Do you deliver?",
        "How much is it?",
        "How long does it take?",
        "How far do you go?",
        "Can I order over the phone?",
        "What's the number?"
    ]

    run_test("conversation_memory_info", questions)


def test_restaurant_info():
    # print("Running restaurant information test... \n")
    questions = [
    "What are your business hours?",
    "What time do you close on Saturday?",
    "Can I order online?",
    "Can I order over the phone?",
    "What's your phone number?",
    "Do you deliver?",
    "How much is the delivery fee?",
    "Can I schedule an order for later?",
    "Do you accept credit cards?",
    "Where are you located?"
]
    # main_test(questions)
    # print()
    run_test("restaurant_info", questions)

def test_edge_cases():
    # print("Running edge case test... \n")
    questions = [
    "Do you sell pizza?",
    "Do you have sushi?",
    "What's your most popular dish?",
    "Do you have gluten-free options?",
    "Is your chicken organic?",
    "Are your shrimp locally sourced?",
    "Can I reserve a table?",
    "Do you cater weddings?",
    "Do you have nutritional information?",
    "Can you guarantee a peanut-free meal?"
]
    # main_test(questions)
    # print()
    run_test("edge_cases", questions)


def test_recommendations():
    # print("Running recommendations test... \n")
    questions = [
    "I'm looking for something spicy.",
    "I don't eat beef. What do you recommend?",
    "I love shrimp. What should I order?",
    "What's a good dinner under $15?",
    "What's good for someone who doesn't like spicy food?",
    "What's similar to General Tso's Chicken?",
    "What's a good first-time order?",
    "I want something with vegetables.",
    "What's your largest portion?",
    "What's a good combination plate?"
]
    # main_test(questions)
    # print()
    run_test("recommendations", questions)


def test_multiple():
    # print("Running multiple question test... \n")
    questions = [
    "Do you have Sesame Chicken and how much is it?",
    "Can I order General Tso's Chicken online and what does it cost?",
    "What shrimp dishes do you have that are spicy?",
    "What time do you close on Friday and do you deliver?",
    "What's your phone number and can I order over the phone?",
    "What comes with the combination plates and how much are they?",
    "What's your most popular spicy chicken dish under $15?",
    "Can I get delivery and approximately how long does it take?"
]
    # main_test(questions)
    # print()
    run_test("multiple", questions)


def test_current():
    # print("Running current test... \n")
    questions = [
        # "How much is Shrimp w. Lobster Sauce?",
        # "What about the pint?",
        # "What's good for someone who doesn't like spicy food?",
        # "What's similar to General Tso's Chicken?",
        # "How much is Shrimp w. Lobster Sauce?",
        # "How much is General Tso's Chicken?"
        # "I'm looking for something spicy.",
        # "I don't eat beef.",
        # "Under $13."

        # "Show me shrimp dishes.",
        # "No lunch specials.",
        # "Under $12."

        # "I want something spicy.",
        # "Actually, not spicy."

        # "Show me spicy lunch specials.",
        # "I don't eat beef."

        # "What's your phone number and can I order over the phone?",
        # "What time do you close Friday and do you deliver?",
        # "What's your address and do you take credit cards?"

        # "I'm looking for something spicy.",
        # "I don't eat beef. What do you recommend?",
        # "I love shrimp. What should I order?",
        # "What's a good dinner under $15?",
        # "What's good for someone who doesn't like spicy food?",
        # "What's similar to General Tso's Chicken?",
        # "What's a good first-time order?"

        # "Show me combination plates with no beef.",
        # "Show me spicy lunch specials with no beef.",
        # "Show me something with beef"

        "I'm looking for something spicy.",
        "I don't eat beef.",
        "Show me something cheap.",
        "reset",
        "Show me something spicy.",
        "No lunch specials.",
        "Show me something cheap.",
        "reset",
        "I don't eat beef.",
        "Show me something spicy.",
        "Show me something with beef."


    ]
    # main_test(questions)
    # print()
    run_test("current", questions)


if __name__ == "__main__":
    # test_repeatable()
    # test_conversation_memory()
    # test_conversation_memory_info()
    # test_restaurant_info()
    # test_edge_cases()
    # test_recommendations()
    # test_multiple()

    test_current()

