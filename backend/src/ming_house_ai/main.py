import sys

from .assistant import MingHouseAssistant
from .client import create_client





def main_test(name, questions: list[str], output=None):

    if output is None:
        output = sys.stdout

    def write(text=""):
        print(text, file=output)
    
    assistant = MingHouseAssistant(create_client())
    
    write("Hello from Ming House AI Assistant!")
    write("Type 'Exit' to quit and close the assistant.")
    write("Type 'reset' to start a new conversation.")

    for question in questions:
        write("Customer: " + str(question))

        if question.lower() in ["exit", "quit", "bye", "close"]:
            write("Assistant: Exiting Now.")
            break

        if question.lower() == "reset":
            assistant.clear_history()
            write("Assistant: Conversation memory cleared.")
            continue

        if not question:
            write("Assistant: Please enter a valid question.")
            continue

        try:
            # if name != "conversation_memory":
            #     assistant.clear_history()
            
            answer = assistant.ask(question)
            write(f"Assistant: {answer}\n\n")

        except Exception as e:
            write(f"Error: {e}")



def main() -> None:

    assistant = MingHouseAssistant(create_client())

    print("Hello from Ming House AI Assistant!")
    print("Type 'Exit' to quit and close the assistant.")
    print("Type 'reset' to start a new conversation.")

    while(True):
        question = input("Customer: ").strip()

        if question.lower() in ["exit", "quit", "bye", "close"]:
            print("Assistant: Exiting Now.")
            break

        if question.lower() == "reset":
            assistant.clear_history()
            print("Assistant: Conversation memory cleared.")
            continue

        if not question:
            print("Assistant: Please enter a valid question.")
            continue

        try:
            # print(f"Is this question a follow-up? {assistant.is_follow_up_question(question)}")
            answer = assistant.ask(question)
            print(f"Assistant: {answer}")

        except Exception as e:
            print(f"Error: {e}")



    # response = ask_assistant("What is the most popular dish?")
    # write(f"AI Assistant: {response}")

if __name__ == "__main__":
    main()
