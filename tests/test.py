
from ming_house_ai.main import main_test

def test_repeatable():

    print("Running repeatable test... \n")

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


    main_test(questions)
    print()


def test_conversation_memory():
    print("Running conversation memory test... \n")
    questions = [
        "How much is Shrimp w. Lobster Sauce?",
        "What about the pint?",
        "And the quart?",
        "Is it spicy?",
        "What comes with it?",
    ]

    main_test(questions)
    print()

def test_restaurant_info():
    print("Running restaurant information test... \n")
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
    main_test(questions)
    print()

def test_edge_cases():
    print("Running edge case test... \n")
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
    main_test(questions)
    print()


def test_recommendations():
    print("Running recommendations test... \n")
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
    main_test(questions)
    print()


def test_multiple():
    print("Running multiple question test... \n")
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
    main_test(questions)
    print()


def test_current():
    print("Running current test... \n")
    questions = [
        "Can I order over the phone?",
        "What is the number?",
        "What time do you close tonight?",
    ]
    main_test(questions)
    print()


if __name__ == "__main__":
    # test_repeatable()
    # test_conversation_memory()
    # test_restaurant_info()
    # test_edge_cases()
    # test_recommendations()
    # test_multiple()

    test_current()

