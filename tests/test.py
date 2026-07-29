
from ming_house_ai.main import main_test

def test_repeatable():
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


if __name__ == "__main__":
    test_repeatable()