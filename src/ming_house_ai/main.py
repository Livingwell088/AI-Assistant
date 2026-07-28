from assistant import ask_assistant







def main() -> None:
    print("Hello from ai-assistant!")
    print("Type 'Exit' to quit and close the assistant.")

    while(True):
        question = input("Customer: ").strip()

        if question.lower() in ["exit", "quit", "bye", "close"]:
            print("Assistant: Exiting Now.")
            break

        if not question:
            print("Assistant: Please enter a valid question.")
            continue

        try:
            answer = ask_assistant(question)
            print(f"Assistant: {answer}")

        except Exception as e:
            print(f"Error: {e}")



    # response = ask_assistant("What is the most popular dish?")
    # print(f"AI Assistant: {response}")

if __name__ == "__main__":
    main()
