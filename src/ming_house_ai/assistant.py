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



class MingHouseAssistant:
    def __init__(self, client: OpenAI) -> None:
        self.client = client

        self.history: list[dict[str, Any]] = []
        self.max_history_messages = 10  # Limit the number of messages in history
        
    def filter_relative(self,
                        results: list[dict],
                        max_score_drop: float = 0.05)-> list[dict]:

        if not results:
            return []

        best_score = results[0]["score"]
        minimum_score = best_score - max_score_drop

        return [result for result in results if result.get("score", 0) >= minimum_score]
    

    def build_retrieval_query(self, question: str) -> str:
        """Add recent conversation context to a follow-up query"""

        if not self.history:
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
            menu_results, 0.1
        )

        

        info_results = information_parser.retrieve(
            question=retrieval_query,
            # index=self.info_index,
            top_k=5
        )

        info_results = self.filter_relative(
            info_results, 0.1
        )

        menu_context = menu_parser.format_context(menu_results)
        information_context = information_parser.format_context(info_results)

        recent_history = self.history[
            -self.max_history_messages:
        ]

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

