import os
from typing import Any

from dotenv import load_dotenv, find_dotenv
from openai import OpenAI
import openai

from menu_parser import format_context, load_index, retrieve
from prompts import SYSTEM_PROMPT


"""Should Coordinate Retrieval and Generation"""



# client = OpenAI()


class MingHouseAssistant:
    def __init__(self, client: OpenAI) -> None:
        self.client = client
        self.index = load_index()

    def ask(self, question: str) -> str:
        """Send a customer question to the AI assistant and return the response."""

        cleaned_question = question.strip()

        if not cleaned_question:
            raise ValueError("Question cannot be empty.")

        results = retrieve(
            question=cleaned_question,
            index=self.index,
            top_k=5
        )

        context = format_context(results)



        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=f"""

    Customer question: {cleaned_question}

    Retrieved Ming House menu context: {context}
"""
        )

        return response.output_text

