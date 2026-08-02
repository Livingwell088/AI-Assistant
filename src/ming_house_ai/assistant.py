import os
from typing import Any

from dotenv import load_dotenv, find_dotenv
from openai import OpenAI
import openai

# from menu_parser import load_index
from .prompts import SYSTEM_PROMPT
from . import menu_parser
from . import information_parser



"""Should Coordinate Retrieval and Generation"""



# client = OpenAI()
FOLLOW_UP_PHRASES = {
    "it",
    "that",
    "that one",
    "this",
    "this one",
    "the first one",
    "the second one",
    "the lunch one",
    "the pint",
    "the quart",
    "what about",
    "how about",
    "and the",
    "is it",
    "does it",
    "can i get it",
    "how much is it",
}




class MingHouseAssistant:
    def __init__(self, client: OpenAI) -> None:
        self.client = client

        self.history: list[dict[str, Any]] = []
        self.max_history_messages = 10  # Limit the number of messages in history
        
    def filter_relative(self,
                        results: list[dict],
                        max_score_drop: float = 0.05,
                        min_score: float = 0)-> list[dict]:

        if not results:
            return []

        best_score = results[0]["score"]
        minimum_score = min(best_score - max_score_drop, min_score)

        return [result for result in results if result.get("score", 0) >= minimum_score]
    

    def is_follow_up_question(self, question: str) -> bool:
        """Return True if the question depends on previous recent conversation"""

        lower = question.strip().lower()

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions="""You are an assistant and your sole purpose is to determine whether or not a customer's question is a follow up to a previous recent question.
            You are only to return back one of two answers: "Yes" or "No". Do not provide any other information or context. Do not explain your answer. Do not provide any reasoning. Do not provide any additional text. Only return one of the two answers: "Yes" or "No".
            """,
            input=f"""
            Customer question: {question}
            Message history: {self.history}
            """.strip(),
        )

        return True if response.output_text.strip().lower() == "yes" else False
        
    def build_retrieval_query(self, question: str) -> str:
        """Add recent conversation context to a follow-up query but not for normal questions"""

        if not self.history or not self.is_follow_up_question(question):
            return question

        recent_messages = self.history[-5:]

        conversation_text = "\n".join(
            f"{message["role"]}: {message["content"]}" for message in recent_messages
        )

        return f"""
            
        Recent Conversation: {conversation_text}

        Current customer question: {question}
    """.strip()

    def trim_history(self) -> None:
        """Keep only the most recent conversation messages."""

        if len(self.history) > self.max_history_messages:
            self.history = self.history[
                -self.max_history_messages:
            ]

    def clear_history(self) -> None:
        """Start a new conversation."""

        self.history.clear()

    def ask(self, question: str) -> str:
        """Send a customer question to the AI assistant and return the response."""

        cleaned_question = question.strip()

        if not cleaned_question:
            raise ValueError("Question cannot be empty.")

        retrieval_query = self.build_retrieval_query(cleaned_question)

        top_k = 5

        menu_results = menu_parser.retrieve(
            question=retrieval_query,
            # index=self.menu_index,
            top_k=top_k
        )

        
        menu_results = self.filter_relative(
            menu_results, 0.1, 0.5
        )

        # for  menu in menu_results:
        #     print(f"Menu result: {menu['text']}")
        #     print(f"Metadata: {menu['metadata']}")
        #     print(f"Distance: {menu['distance']}")
        #     print(f"Score: {menu['score']}")
        #     print("\n")
        

        

        info_results = information_parser.retrieve(
            question=retrieval_query,
            # index=self.info_index,
            top_k=5
        )


        # for info in info_results:
        #     print(f"Information result: {info['text']}")
        #     print(f"Metadata: {info['metadata']}")
        #     print(f"Distance: {info['distance']}")
        #     print(f"Score: {info['score']}")
        #     print("\n")

        
        # print("\n After filtering information results: \n")

        info_results = self.filter_relative(
            info_results, 0.1, 0.55
        )
        
        # for info in info_results:
        #     print(f"Information result: {info['text']}")
        #     print(f"Metadata: {info['metadata']}")
        #     print(f"Distance: {info['distance']}")
        #     print(f"Score: {info['score']}")
        #     print("\n")

        menu_context = menu_parser.format_context(menu_results)
        information_context = information_parser.format_context(info_results)

        recent_history = self.history[
            -self.max_history_messages:
        ]

        if self.is_follow_up_question(cleaned_question):
            model_input: list[dict[str, Any]] = [
                *recent_history,
                {
                    "role": "user",
                    "content": f"""
        Current customer question:
        {cleaned_question}

        Retrieved Ming House menu context:
        {menu_context or "No relevant menu information was found."}

        Retrieved Ming House restaurant information:
        {information_context or "No relevant restaurant information was found."}

        Use the recent conversation to understand references such as:
        "it", "that one", "the lunch one", "the pint", and "the first dish".

        Use the retrieved context as the source of truth for menu prices,
        sizes, hours, policies, and restaurant information.

        If the reference is ambiguous, ask the customer to clarify.
        """.strip(),
                },
            ]

        else:
            model_input = f"""

    Customer question: {cleaned_question}

    Retrieved Ming House menu context:
    {menu_context}

    Retrieved Ming House restaurant information:
    {information_context}
    
"""

        # print(menu_context)
        # print(information_context)
        # print(model_input)

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=model_input,
        )

        answer = response.output_text

        self.history.append(
            {
                "role": "user",
                "content": cleaned_question,
            }
        )

        self.history.append(
            {
                "role": "assistant",
                "content": answer,
            }
        )

        self.trim_history()

        return answer

