import os
import re
from typing import Any

from dotenv import load_dotenv, find_dotenv
from openai import OpenAI
import openai

from ming_house_ai.client import create_client

from .MenuConstraints import MenuConstraints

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


    def debug_results(self, label, results):
        print(f"\n--- {label} ---")
        for result in results:
            print(f"score={result.get('score')}")
            print(result["text"])
            print()

    def debug_query(self, question, followup, active_menu, active_topic, route, rewritten_query, menu_results, filtered_menu, info_results, filtered_info):
        print(f"\n--- {question} ---")
        print(f"\nFOLLOW-UP:")
        print(followup)

        print(f"\nACTIVE MENU ITEM:")
        print(active_menu)

        print(f"\nACTIVE INFORMATION TOPIC:")
        print(active_topic)

        print(f"\nROUTE:")
        print(route)

        print(f"\nORIGINAL QUERY:")
        print(question)

        print(f"\nREWRITTEN QUERY:")
        print(rewritten_query)

        print(f"\nRAW MENU RESULTS:")
        for result in menu_results:
            print(f"score={result.get('score')}")
            print(result["text"])
            print()

        print(f"\nFILTERED MENU RESULTS:")
        for result in filtered_menu:
            print(f"score={result.get('score')}")
            print(result["text"])
            print()

        print(f"\nRAW INFO RESULTS:")
        for result in info_results:
            print(f"score={result.get('score')}")
            print(result["text"])
            print()

        print(f"\nFILTERED INFO RESULTS:")
        for result in filtered_info:
            print(f"score={result.get('score')}")
            print(result["text"])
            print()
    

    def validate_question(self, question: str) -> str:
        """Validate the customer question and check that the question is valid"""

        cleaned_question = question.strip()

        if not cleaned_question:
            raise ValueError("Question cannot be empty.")

        return cleaned_question


    def is_follow_up_question(self, question: str) -> bool:
        """Determine whether the current question depends on recent context."""

        # if not self.history:
        #     return False

        # normalized = question.strip().lower()

        # obvious_follow_up_starts = (
        #     "what about",
        #     "how about",
        #     "and ",
        #     "is it",
        #     "does it",
        #     "can i get it",
        #     "how much is it",
        #     "what comes with it",
        # )

        # if normalized.startswith(obvious_follow_up_starts):
        #     return True

        # obvious_references = {
        #     "it",
        #     "that",
        #     "that one",
        #     "this one",
        #     "the pint",
        #     "the quart",
        #     "the lunch one",
        #     "the first one",
        #     "the second one",
        # }

        # if normalized in obvious_references:
        #     return True

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=("""
            Determine whether the CURRENT customer question requires the recent
conversation in order to be understood.

Return only Yes or No.

Rules:
- Return No if the current question is complete and understandable by itself.
- A question is not a follow-up merely because it is about a similar topic.
- Return Yes only when the question contains a reference whose meaning
  depends on prior context, such as 'it', 'that one', 'the pint',
  'the first one', or an omitted subject.
"""
),
            input=f"""
        Recent conversation:
        {self.history[-4:]}

        Current question:
        {question}
        """.strip(),
            )

        return response.output_text.strip().lower() == "yes"


    def route_question(self, question: str) -> str:
        """Determine whether the question asked is about the menu, restaurant info, or both"""

        question = question.lower()

        menu_keywords = {
            "menu",
            "dish",
            "food",
            "price",
            "spicy",
            "chicken",
            "beef",
            "shrimp",
            "pork",
            "rice",
            "noodle",
            "lo mein",
            "chow mein",
            "egg foo young",
            "general tso",
            "sesame",
            "sweet and sour",
            "kung pao"
            }

        information_keywords = {
            "hours",
            "open",
            "close",
            "phone",
            "number",
            "address",
            "location",
            "parking",
            "deliver",
            "delivery",
            "pickup",
            "online",
            "doordash",
            "payment",
            "credit card",
            "schedule",
            "cancel",
        }

        needs_menu = any(keyword in question for keyword in menu_keywords)
        needs_info = any(keyword in question for keyword in information_keywords)

        if needs_menu and needs_info:
            return "both"

        if needs_menu:
            return "menu"

        if needs_info:
            return "info"

        return "both"
    

    def build_retrieval_query(self, question: str, is_follow_up: bool) -> str:
        """Add recent conversation context to a follow-up query but not for normal questions"""

        if not is_follow_up:
            return question

        if self.active_menu_item:
            number = self.active_menu_item.get("number")
            name = self.active_menu_item.get("name")
            category = self.active_menu_item.get("category")

            return self.rewrite_menu_follow_up(
                question=question,
                number=number,
                name=name,
                category=category
            )
        # (
        #         f"Menu item number {number}: {name}. "
        #         f"Category: {category}. "
        #         f"Customer follow-up: {question}"
        #     )

        previous_question = [
            message["content"] for message in self.history if message["role"] == "user"
        ]

        if previous_question:
            return (
                f"Previous customer question: {previous_question[-1]}. \n"
                f"Customer follow-up: {question}"
            )

        return question
    

    def rewrite_menu_follow_up(self, question: str, number: str, name: str,category: str) -> str:
        """Turn a menu follow-up into a standalone search query."""

        normalized = question.lower()

        subject = f"{number}. {name} {category}".strip()

        if "pint" in normalized:
            return f"{subject} pint price"

        if "quart" in normalized:
            return f"{subject} quart price"

        if "spicy" in normalized:
            return f"{subject} spicy status"

        if "what comes with" in normalized:
            return f"{subject} serving sides included"

        if "how much" in normalized or "price" in normalized:
            return f"{subject} price"

        return f"{subject}. Customer follow-up: {question}"

    

    def retrieve_context(self, retrieval_query: str, route: str, menu_where: dict | None = None, menu_top_k: int = 5) -> tuple[list[dict], list[dict]]:
        """Retrieve relevant Menu and Restaurant Information context from ChromaDB."""

        menu_results = []
        info_results = []

        if route in {"menu", "both"}:
            menu_results = menu_parser.retrieve(
                question=retrieval_query,
                top_k=menu_top_k,
                where=menu_where
            )

        if route in {"info", "both"}:
            info_results = information_parser.retrieve(
                question=retrieval_query,
                top_k=4
            )


        return menu_results, info_results



    def filter_context(self, menu_results: list[dict], info_results: list[dict]) -> tuple[list[dict], list[dict]]:
        """Filter the retrieved menu and restaurant information context to keep only the relevant results based on score thresholds."""

        print(f"\n MENU SCORES")
        menu_results = self.filter_relative(
            menu_results, max_score_drop=0.1, min_score=0.28
        )

        # for  menu in menu_results:
            # print(f"Menu result: {menu['text']}")
            # print(f"Metadata: {menu['metadata']}")
            # print(f"Distance: {menu['distance']}")
            # print(f"Score: {menu['score']}")
            # print("\n")

        print(f"INFO SCORES")
        info_results = self.filter_relative(
            info_results, max_score_drop=0.12, min_score=0.24
        )

        # for info in info_results:
        #     print(f"Information result: {info['text']}")
        #     print(f"Metadata: {info['metadata']}")
        #     print(f"Distance: {info['distance']}")
        #     print(f"Score: {info['score']}")
        #     print("\n")

        return menu_results, info_results

    def format_contexts(self, menu_results: list[dict], info_results: list[dict]) -> tuple[list[dict], list[dict]]:
        """Format the retrieved menu and restaurant information context."""

        menu_context = menu_parser.format_context(menu_results)
        information_context = information_parser.format_context(info_results)

        return menu_context, information_context
    

    def update_conversation_state(self, menu_results: list[dict], is_follow_up: bool) -> None:
        """Update the active menu item based on the retrieved menu results
        Only save when the retrieval clearly points to one item"""

        if is_follow_up:
            return

        if len(menu_results) != 1:
            self.active_menu_item = None
            return
        
        if not is_follow_up:
            self.update_active_menu_item(menu_results)


    def build_model_input(self, cleaned_question: str, menu_context: str, information_context: str, is_follow_up: bool) -> list[dict[str, str]]:
        """Build the input for the AI model based on the current question and retrieved context."""

        current_prompt = f"""
        
            Current Customer question: {cleaned_question}
        
            Retrieved Ming House menu context:
            {menu_context}
        
            Retrieved Ming House restaurant information:
            {information_context}
            
        """

        if is_follow_up:
            model_input: list[dict[str, str]] = [
                *self.history[-4:],
                {"role": "user", "content": current_prompt},]

        else:
            model_input: list[dict[str, str]] = [
                {"role": "user", "content": current_prompt},]

        

        return model_input
        

    def generate_answer(self, model_input: list[dict[str, str]]) -> str:
        """Generate the final answer from the AI model response."""

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=model_input,
        )

        answer = response.output_text

        return answer

    

    def save_turn(self, cleaned_question: str, answer: str) -> None:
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


    def filter_relative(self,
                        results: list[dict],
                        max_score_drop: float = 0.05,
                        min_score: float = 0)-> list[dict]:

        if not results:
            return []

        best_score = results[0]["score"]
        minimum_score = max(best_score - max_score_drop, min_score)

        # print(f"\nMIN_SCORE: {min_score}")
        # print(f"MAX_SCORE_DROP: {max_score_drop}")
        # print(F"FINAL_CUTOFF: {minimum_score}")

        return [result for result in results if result.get("score", 0) >= minimum_score]
    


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
    
    

    def trim_history(self) -> None:
        """Keep only the most recent conversation messages."""

        if len(self.history) > self.max_history_messages:
            self.history = self.history[
                -self.max_history_messages:
            ]

    def clear_history(self) -> None:
        """Reset all conversation state."""

        self.history.clear()
        self.active_info_topic = None
        self.active_menu_item = None


    def extract_menu_constraints(self, query: str) -> MenuConstraints:
        """Extracts menu constraints from the query using an LLM"""

        response = self.client.responses.parse(
            model="gpt-4.1-mini",
            instructions="""
    Extract menu-search constraints from the customer's message.

    Do not answer the question.

    Only extract constraints that the customer explicitly states or clearly implies.

    Possible fields:
    - category
    - group_type
    - protein
    - exclude_categories
    - spicy
    - min_price
    - max_price
    - size
    - option
    - menu_number
    - dish_name

    Rules:
    - Use null when a scalar constraint is not present.
    - Use an empty list when there are no excluded categories.
    - Do not invent constraints.
    - Preserve menu names or numbers when explicitly provided. 
    - category is for a specific printed menu category.  
    - group_type is for broad customer language that may map to several categories.
    - "lunch special" → category = "Lunch Special"
    - "special combination plate" → category = "Special Combination Plates"
    - "combo", "plate", "combination plate" → group_type = "combo" 
    - Do not convert broad words like "combo" into one exact category.
    - size is for portion/container size/quantity such as small, large, pint, quart, pt, qt, etc.
    - option is for selectable menu options such as french fries, pork fried rice, shrimp fried rice, etc.
    - Do not include the option text inside other fields like dish_name.

    Dish Name Rules:
    - dish_name should contain the full named dish when the customer refers to a specific dish.
    - Words such as "with", "w.", sauce names, vegetables, or preparation style are normally part of dish_name.
    - option is only for selectable variants/sides such as:
        French Fries, Pork Fried Rice, Shrimp Fried Rice, Chicken, Beef, Pint, Quart, etc.
    - "Shrimp with Lobster Sauce" -> dish_name = "Shrimp with Lobster Sauce", option = null
    - "Fried Half Chicken with Pork Fried Rice" -> dish_name = "Fried Half Chicken", option = "Pork Fried Rice"

    """,
            input=query,
            text_format=MenuConstraints,
        )

        return response.output_parsed


    def normalize_category(
        self,
        category: str | None,
        ) -> str | None:

        CATEGORY_ALIASES = {
        "lunch": "Lunch Special",
        "lunch special": "Lunch Special",
        "lunch specials": "Lunch Special",

        "combination plate": "Special Combination Plates",
        "combination plates": "Special Combination Plates",
        "combo": "Special Combination Plates",
        "combos": "Special Combination Plates",

        "chef specialty": "Chefs Specialties",
        "chef specialties": "Chefs Specialties",
        "chef's specialties": "Chefs Specialties",

        "seafood": "Seafood",
        "shrimp": "Seafood",
        "poultry": "Poultry",
        "chicken": "Poultry",
        "beef": "Beef",
        "pork": "Pork",

        "appetizer": "Appetizer",
        "appetizers": "Appetizer",

        "soup": "Soup",
        "soups": "Soup",

        "chow mein": "Chow Mein",

        "rice": "Fried Rice",
        "fried rice": "Fried Rice",

        "lomein": "Lo Mein",
        "lo mein": "Lo Mein",

        "mei fun": "Mei Fun",
        "rice noodle": "Mei Fun",

        "egg foo young": "Egg Foo Young",

        "sweet and sour": "Sweet And Sour",
        "sweet & sour": "Sweet And Sour",

        "veg": "Vegetable",
        "veggie": "Vegetable",
        "vegetable": "Vegetable",

        "moo shu": "Moo Shu",

        "healthy": "Special Healthy Diet",
        "healthy diet": "Special Healthy Diet",
        "special healthy diet": "Special Healthy Diet",

        "american dish": "American Dish",

        "other": "Other"



    }

        if category is None:
            return None

        normalized = category.strip().lower()

        return CATEGORY_ALIASES.get(
            normalized,
            category,
        )


    def normalize_menu_name(
        self,
        name: str,
    ) -> str:
        normalized = name.lower()


        replacements = {
            " w. ": " with ",
            " w/ ": " with ",
            "&": " and ",
            "'": ""
        }

        for old, new in replacements.items():
            normalized = normalized.replace(old, new)


        normalized = re.sub(
            r"[^a-z0-9\s]",
            "",
            normalized,
        )

        normalized = " ".join(
            normalized.split()
        )

        return normalized


    def build_menu_where(
            self,
            constraints: MenuConstraints
    ) -> dict | None:
        """Takes constraints from the user query and returns the where filter"""

        filters = []

        category = self.normalize_category(constraints.category)

        if category is not None:
            filters.append({
                "category": category
            })

        elif constraints.group_type == "combo":
            filters.append({
                "category": {
                    "$in": list({
                    "Special Combination Plates",
                    "All Day Special",
                    "Lunch Special",
                    "American Dishes",
                })
                }
            })

        if constraints.spicy is not None:
            filters.append({
                "spicy": constraints.spicy
            })

        if constraints.menu_number is not None:
            filters.append({
                "number": constraints.menu_number.strip().upper()
            })

        if constraints.exclude_categories:
            normalized_exclusions = [
                self.normalize_category(category)
                for category in constraints.exclude_categories
            ]

            normalized_exclusions = [
                category
                for category in normalized_exclusions
                if category is not None
            ]

            if normalized_exclusions:
                filters.append({
                    "category": {
                        "$nin": normalized_exclusions
                    }
                })

        if not filters:
            return None

        if len(filters) == 1:
            return filters[0]

        return {
            "$and": filters
        }

    def matches_protein(self, result: dict, protein: str | None) -> bool:
        """Check whether a retrieved menu item matches the requestd protein."""

        if protein is None:
            return True

        metadata = result.get("metadata", {})
        name = str(metadata.get("name", "")).lower()

        requested_protein = protein.strip().lower()

        return requested_protein in name


    def matches_price(self, result: dict, constraints: MenuConstraints) -> bool:
        """Check whether a retrieved menu item matches the requested price"""

        metadata = result.get("metadata", {})

        min_price = metadata.get("min_price")
        max_price = metadata.get("max_price")

        if min_price is None or max_price is None:
            return True

        if constraints.max_price is not None:
            if min_price > constraints.max_price:
                return False

        if constraints.min_price is not None:
            if max_price < constraints.min_price:
                return False

        return True


    def matches_size(self, result:dict, size: str | None) -> bool:
        """Checks whether the menu item contains the requested size/option"""

        if size is None:
            return True

        # print("\nSIZE CHECK")
        # print("Requested:", size)
        # print("Item:", result.get("metadata", {}).get("name"))
        # print("Text:", result.get("text"))

        text = result.get("text", "").lower()
        normalized_size = size.strip().lower()


        SIZE_ALIASES = {
            "small": ["small", "sm", "pint", "pt", "(pt)"],
            "large": ["large", "lg", "quart", "qt", "(qt)"],
        }

        # Figure out which group the requested size belongs to
        requested_group = None

        for group, aliases in SIZE_ALIASES.items():
            if normalized_size in aliases:
                requested_group = group
                break

        # Not a standard size.
        # Could be an American Dish option such as "shrimp fried rice".
        if requested_group is None:
            return normalized_size in text

        return any(
            alias in text
            for alias in SIZE_ALIASES[requested_group]
        )


    def matches_dish_name(self, result: dict, dish_name: str) -> bool:
        """Check whether the retrieved item matches the requested dish name"""

        if dish_name is None:
            return True

        metadata = result.get("metadata", {})
        result_name = str(metadata.get("name", ""))

        requested = self.normalize_menu_name(dish_name)
        actual = self.normalize_menu_name(result_name)

        # If exact match
        if requested == actual:
            return True

        # If one is a subword/subset of another
        if requested in actual or actual in requested:
            return True
        
        # Get the set of letters in each name
        requested_tokens = set(requested.split())
        actual_tokens = set(actual.split())

        if not requested_tokens:
            return False

        # Overlap is the number of shared letters / total letters
        overlap = len(
            requested_tokens & actual_tokens
        ) / len(requested_tokens)

        # Return if 80% match
        return overlap >= 0.8






    def apply_menu_constraints(self, results: list[dict], constraints: MenuConstraints) -> list[dict]:
        """Apply constraints that are not handled directly by the RAG"""

        filtered_results = []

        # Protein / Price first
        for result in results:
            if not self.matches_dish_name(result, constraints.dish_name):
                continue

            if not self.matches_protein(result, constraints.protein):
                continue

            if not self.matches_price(result, constraints):
                continue

            filtered_results.append(result)

        # size or option
        requested_variant = (
            constraints.size if constraints.size is not None
            else constraints.option
        )

        # No requested size/option
        if requested_variant is None:
            return filtered_results

        # Try to find provided size/option
        matches = [
            result for result in filtered_results
            if self.matches_size(result, requested_variant)
        ]

        # If sizes/options matches, return
        if matches:
            return matches

        # Else, keep the original results, assistant should mention exact size not found
        return filtered_results    


    def lookup_by_menu_number():
        """Search by the menu number when given"""
        pass


        
    def ask(self, question: str) -> str:
        """Send a customer question to the AI assistant and return the response."""

        # 1. Validate
        cleaned_question = self.validate_question(question)

        # 2. Determine whether this is a follow up question (depends on conversation memory)
        is_follow_up = self.is_follow_up_question(cleaned_question)

        # 3. Rewrite the query (only genuine follow-ups)
        retrieval_query = self.build_retrieval_query(cleaned_question, is_follow_up)

        # 4. Determine the route
        route = self.route_question(cleaned_question)

        if is_follow_up:
            if self.active_menu_item:
                route = "menu"
            elif self.active_info_topic:
                route = "info"

        # 5. Extract menu constraints when retrieval is needed
        menu_where = None
        constraints = None

        if route in {"menu", "both"}:
            constraint_query = (retrieval_query if is_follow_up else cleaned_question)

            constraints = self.extract_menu_constraints(constraint_query)

            menu_where = self.build_menu_where(constraints)

        print("\n--- MENU CONSTRAINTS ---")
        print(constraints)

        print("\n--- CHROMA WHERE ---")
        print(menu_where)

        # 6. Retrieve candidates
        menu_results, info_results = self.retrieve_context(retrieval_query, route, menu_where, menu_top_k=15 if constraints else 5)

        # 7. Apply non-Chroma constraints
        if constraints is not None:
            menu_results = self.apply_menu_constraints(menu_results, constraints)
        
        # 8. Apply context filtering
        filtered_menu_results, filtered_info_results = self.filter_context(menu_results, info_results)

        # 9. Debug
        # self.debug_query(question=question,
        #     followup=is_follow_up,
        #     active_menu=self.active_menu_item,
        #     active_topic=self.active_info_topic,
        #     route=route,
        #     rewritten_query=retrieval_query,
        #     menu_results=menu_results,
        #     filtered_menu=filtered_menu_results,
        #     info_results=info_results,
        #     filtered_info=filtered_info_results)

        # 10. Update conversation state
        self.update_conversation_state(filtered_menu_results, is_follow_up)

        # 11. Format retrieved context
        menu_context, information_context = self.format_contexts(filtered_menu_results, filtered_info_results)

        # 12. Build the model input
        model_input = self.build_model_input(cleaned_question, menu_context, information_context, is_follow_up)

        # 13. Generate answer
        answer = self.generate_answer(model_input)

        # 14. Save the conversation
        self.save_turn(cleaned_question, answer)

        # 15. Keep the most recent conversation histories
        self.trim_history()

        return answer


def main():
    query = "I want something spicy with shrimp under $15"

    assistant = MingHouseAssistant(create_client())

    constraints = assistant.extract_menu_constraints(query)

    where = assistant.build_menu_where(constraints)

    print(constraints)
    print(where)

if __name__ == "__main__":
    main()