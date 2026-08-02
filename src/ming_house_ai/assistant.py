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
        self.max_history_messages = 6  # Limit the number of messages in history

        # self.is_follow_up = False
        self.active_menu_item: dict[str, Any] | None = None
        self.active_info_topic: str | None = None



    def filter_relative(self,
                        results: list[dict],
                        max_score_drop: float = 0.05,
                        min_score: float = 0)-> list[dict]:

        if not results:
            return []

        best_score = results[0]["score"]
        minimum_score = min(best_score - max_score_drop, min_score)

        return [result for result in results if result.get("score", 0) >= minimum_score]
    

    # def is_follow_up_question(self, question: str) -> bool:
    #     """Return True if the question depends on previous recent conversation"""

    #     lower = question.strip().lower()

    #     response = self.client.responses.create(
    #         model="gpt-4.1-mini",
    #         instructions="""You are an assistant and your sole purpose is to determine whether or not a customer's question is a follow up to a previous recent question.
    #         You are only to return back one of two answers: "Yes" or "No". Do not provide any other information or context. Do not explain your answer. Do not provide any reasoning. Do not provide any additional text. Only return one of the two answers: "Yes" or "No".
    #         """,
    #         input=f"""
    #         Customer question: {question}
    #         Message history: {self.history}
    #         """.strip(),
    #     )

    #     return True if response.output_text.strip().lower() == "yes" else False
    

    def is_follow_up_question(self, question: str) -> bool:
        """Determine whether the question depends on recent context."""

        if not self.history:
            return False

        normalized = question.strip().lower()

        obvious_follow_up_starts = (
            "what about",
            "how about",
            "and ",
            "is it",
            "does it",
            "can i get it",
            "how much is it",
            "what comes with it",
        )

        if normalized.startswith(obvious_follow_up_starts):
            return True

        obvious_references = {
            "it",
            "that",
            "that one",
            "this one",
            "the pint",
            "the quart",
            "the lunch one",
            "the first one",
            "the second one",
        }

        if normalized in obvious_references:
            return True

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=(
                "Determine whether the current customer question depends on "
                "the recent conversation. Return only Yes or No."
            ),
            input=f"""
    Recent conversation:
    {self.history[-4:]}

    Current question:
    {question}
    """.strip(),
        )

        return response.output_text.strip().lower() == "yes"


    def update_active_menu_item(
            self,
            menu_results: list[dict[str, Any]]
    ) -> None:
        """Save the best retrieved menu item as the active subject"""

        if not menu_results:
            return

        metadata = menu_results[0].get("metadata", {})

        number = metadata.get("number")
        name = metadata.get("name")
        category = metadata.get("category")

        if not name:
            return 

        self.active_menu_item = {
            "number": str(number or ""),
            "name": str(name),
            "category": str(category or ""),
        }
    

    def build_retrieval_query(self, question: str, is_follow_up: bool) -> str:
        """Add recent conversation context to a follow-up query but not for normal questions"""


        if not is_follow_up:
            return question

        if self.active_menu_item:
            number = self.active_menu_item.get("number")
            name = self.active_menu_item.get("name")
            category = self.active_menu_item.get("category")

            return (
                f"Menu item number {number}: {name}. "
                f"Category: {category}. "
                f"Customer follow-up: {question}"
            )

        previous_question = [
            message["content"] for message in self.history if message["role"] == "user"
        ]

        if previous_question:
            return (
                f"Previous customer question: {previous_question[-1]}. \n"
                f"Customer follow-up: {question}"
            )

        return question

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

        is_follow_up = self.is_follow_up_question(cleaned_question)

        retrieval_query = self.build_retrieval_query(cleaned_question, is_follow_up)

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

        if not is_follow_up:
            self.update_active_menu_item(menu_results)
        

        menu_context = menu_parser.format_context(menu_results)
        information_context = information_parser.format_context(info_results)

        # recent_history = self.history[
        #     -self.max_history_messages:
        # ]

        
        current_prompt = f"""

    Current Customer question: {cleaned_question}

    Retrieved Ming House menu context:
    {menu_context}

    Retrieved Ming House restaurant information:
    {information_context}
    
"""

        # print(menu_context)
        # print(information_context)
        # print(model_input)

        if is_follow_up:
            model_input: list[dict[str, str]] = [
                *self.history[-4:],
                {"role": "user", "content": current_prompt},]

        else:
            model_input: list[dict[str, str]] = [
                {"role": "user", "content": current_prompt},]

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=model_input,
        )

        answer = response.output_text

        self.history.extend(
        [
            {
                "role": "user",
                "content": cleaned_question,
            },
            {
                "role": "assistant",
                "content": answer,
            },
        ]
    )

        self.trim_history()

        return answer

