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
        self.menu_index = menu_parser.load_index()
        self.info_index = information_parser.load_index()


    # def filter_results(self,
    #         results: list[dict],
    #         minimum_score: float
    # ) -> list[dict]:
    #     return [result for result in results if result.get("score", 0) >= minimum_score]

    def filter_relative(self,
                        results: list[dict],
                        max_score_drop: float = 0.05)-> list[dict]:

        if not results:
            return []

        best_score = results[0]["score"]
        minimum_score = best_score - max_score_drop

        return [result for result in results if result.get("score", 0) >= minimum_score]
    


    def ask(self, question: str) -> str:
        """Send a customer question to the AI assistant and return the response."""

        cleaned_question = question.strip()

        if not cleaned_question:
            raise ValueError("Question cannot be empty.")

        top_k = 5

        menu_results = menu_parser.retrieve(
            question=cleaned_question,
            index=self.menu_index,
            top_k=top_k
        )

        # menu_results = self.filter_results(
        #     menu_results,
        #     minimum_score = 0.40
        # )

        menu_results = self.filter_relative(
            menu_results, 0.1
        )
        # print(menu_results[0]["metadata"])


        # menu_results = menu_parser.expand_menu_variants(
        #     results=menu_results,
        #     index=self.menu_index,
        # )

        

        info_results = information_parser.retrieve(
            question=cleaned_question,
            index=self.info_index,
            top_k=5
        )

        # info_results = self.filter_results(
        #     info_results,
        #     minimum_score = 0.35
        # )

        info_results = self.filter_relative(
            info_results
        )

        menu_context = menu_parser.format_context(menu_results)
        information_context = information_parser.format_context(info_results)

        # print("\nMENU RESULTS")
        # for result in menu_results:
        #     print(result["score"], result["text"])

        # print("\nINFO RESULTS")
        # for result in info_results:
        #     print(result["score"], result["text"])

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=f"""

    Customer question: {cleaned_question}

    Retrieved Ming House menu context: {menu_context}

    Retrieved Ming House information context: {information_context}
"""
        )
#     

        return response.output_text

