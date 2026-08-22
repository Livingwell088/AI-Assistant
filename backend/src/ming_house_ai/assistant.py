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

from datetime import datetime, time
from zoneinfo import ZoneInfo


DEBUG = os.getenv("DEBUG", "false").lower() == "true"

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
        self.active_menu_subject: str | None = None
        self.active_menu_item: dict[str, Any] | None = None
        self.active_info_topic: str | None = None

        self.active_menu_constraints: MenuConstraints | None = None
        self.persistent_menu_preferences: MenuConstraints | None = None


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


    def answer_deterministic_policy_question(self, question: str) -> str | None:
        """Answer policy/limitation questions that must not rely on inference."""

        normalized = " ".join(question.lower().split())

        if re.search(r"\bdeliver(?:y)? to me\b", normalized):
            return (
                "Ming House delivers to most locations in Worcester within "
                "approximately 4 miles. I can't confirm whether your address is "
                "within the delivery area without its location, so please call "
                "Ming House to confirm. The delivery fee is usually $2.00 but may "
                "vary depending on distance, weather, or holidays."
            )

        if "schedule" in normalized and "order" in normalized:
            return (
                "Scheduled orders may be available, particularly for larger "
                "orders. Please call Ming House to arrange one."
            )

        if "gluten-free" in normalized or "gluten free" in normalized:
            return (
                "The Ming House menu does not identify any items as gluten-free, "
                "so I can't confirm or recommend a gluten-free dish. Please call "
                "the restaurant to ask about ingredients, sauces, preparation, "
                "and possible cross-contact."
            )

        if "reserv" in normalized and ("table" in normalized or "seat" in normalized):
            return (
                "Ming House offers dine-in service, but the available restaurant "
                "information does not specify whether table reservations are "
                "accepted. Please call the restaurant to confirm."
            )

        if "popular" in normalized or "best-selling" in normalized or "best selling" in normalized:
            return (
                "Ming House does not provide popularity or sales-ranking data, so "
                "I can't identify a most popular dish. I can recommend dishes based "
                "on your preferred protein, spice level, category, or price range."
            )

        if re.search(r"\bcheap\b", normalized):
            return (
                "What price range do you have in mind? I can recommend menu items "
                "within a specific budget."
            )

        if "largest portion" in normalized:
            return (
                "For menu items offered in both pint and quart sizes, the quart is "
                "the larger option. The menu does not provide comparable portion "
                "measurements across all categories, so I can't identify one "
                "overall largest portion."
            )

        return None


    def starts_new_broad_menu_search(
        self,
        question: str,
        constraints: MenuConstraints | None,
    ) -> bool:
        """Return whether a complete broad request should replace the active dish."""

        if constraints is None:
            return False

        normalized = " ".join(question.lower().split())
        has_broad_constraint = bool(
            constraints.protein
            or constraints.category
            or constraints.group_type
        )
        broad_request_phrases = (
            "show me",
            "recommend",
            "what should i order",
            "what do you recommend",
        )

        asks_for_dishes = bool(
            re.search(r"\b(?:what|which)\b.*\bdishes\b", normalized)
        )

        return has_broad_constraint and (
            asks_for_dishes
            or any(phrase in normalized for phrase in broad_request_phrases)
        )


    def preserve_explicit_dish_subject(
        self,
        constraints: MenuConstraints | None,
        menu_results: list[dict],
    ) -> None:
        """Keep an explicitly named dish active across multi-version results."""

        if constraints and constraints.dish_name and menu_results:
            self.active_menu_subject = constraints.dish_name


    def is_follow_up_question(self, question: str) -> bool:
        """Determine whether the current question depends on recent context."""


        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions=("""
            Determine whether the CURRENT customer question requires the recent
            conversation in order to be understood.

            A message that adds/removes/modifies a constraint on the previous request 
            is a follow-up even if the message is grammatically understandable by itself.

            Return only Yes or No.

            Rules:
            - Return No if the current question is complete and understandable by itself.
            - A question is not a follow-up merely because it is about a similar topic.
            - Return Yes only when the question contains a reference whose meaning
            depends on prior context, such as 'it', 'that one', 'the pint',
            'the first one', or an omitted subject.

            Examples:
            Previous: "Show me shrimp dishes."
            Current: "No lunch specials."
            -> Yes

            Previous: "Show me chicken dishes."
            Current: "Nothing with broccoli."
            -> Yes

            Previous: "Show me combination plates."
            Current: "No pork."
            -> Yes

            Previous: "I want shrimp."
            Current: "Under $12."
            -> Yes

            Previous: "Do you deliver?",
            Current: "How much is it?",
            -> Yes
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

    def is_menu_constraint_improvement(self, question: str) -> bool:
        """Returns whether the current message is improving upon the previous menu request or starting a new menu query"""

        response = self.client.responses.create(
            model="gpt-4.1-mini",
            instructions="""
        Determine whether the CURRENT customer message REFines the previous
        menu request by adding, removing, or changing a constraint.

        Return only Yes or No.

        Return Yes when the customer is modifying the existing search.

        Examples:

        Previous: "Show me spicy chicken."
        Current: "Under $13."
        -> Yes

        Previous: "Show me shrimp dishes."
        Current: "No lunch specials."
        -> Yes

        Previous: "I want something spicy."
        Current: "I don't eat beef."
        -> Yes

        Previous: "Show me combination plates."
        Current: "Only chicken."
        -> Yes

        Return No when the current message starts a new recommendation/search
        that can stand on its own, even if it is conversationally related.

        Previous: "I want shrimp."
        Current: "What's a good dinner under $15?"
        -> No

        Previous: "I want spicy food."
        Current: "I love shrimp. What should I order?"
        -> No

        Previous: "What's similar to General Tso's?"
        Current: "What's a good first-time order?"
        -> No

        Previous: "What's good under $15?"
        Current: "I want something with vegetables."
        -> No

        Previous: "Show me spicy food."
        Current: "What's good for someone who doesn't like spicy food?"
        -> No
    """,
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

    def route_menu_follow_up(
        self,
        question: str,
    ) -> str:

        normalized = question.lower()

        info_needed_phrases = (
            "what comes with",
            "come with",
            "served with",
            "what does it include",
            "included",
        )

        if any(
            phrase in normalized
            for phrase in info_needed_phrases
        ):
            return "both"

        return "menu"
    

    def build_retrieval_query(self, question: str, is_follow_up: bool) -> str:
        """Add recent conversation context to a follow-up query but not for normal questions"""

        if not is_follow_up:
            return question

        # If one specific meny item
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

        # If active menu subject
        if self.active_menu_subject:
            return self.rewrite_menu_follow_up(
                question=question,
                name=self.active_menu_subject
            )

        if self.active_info_topic:
            return self.rewrite_info_follow_up(question, self.active_info_topic)

        
        previous_question = [
            message["content"] for message in self.history if message["role"] == "user"
        ]

        if previous_question:
            return (
                f"Previous customer question: {previous_question[-1]}. \n"
                f"Customer follow-up: {question}"
            )

        return question
    

    def rewrite_menu_follow_up(self, question: str, name: str, number: str | None = None, category: str | None = None) -> str:
        """Turn a menu follow-up into a standalone search query."""

        normalized = question.lower()

        parts = []

        if number:
            parts.append(number)

        parts.append(name)

        if category:
            parts.append(category)

        full_subject = " ".join(parts).strip()

        if "pint" in normalized:
            return f"{full_subject} pint price"

        if "quart" in normalized:
            return f"{full_subject} quart price"

        if "spicy" in normalized:
            return f"{full_subject} spicy status"

        if "what comes with" in normalized:
            return f"{full_subject} serving sides included"

        if "how much" in normalized or "price" in normalized:
            return f"{full_subject} price"

        return f"{full_subject}. Customer follow-up: {question}"


    def rewrite_info_follow_up(self, question: str, topic: str) -> str:
        """Turn a restaurant info follow-up into a standalone query"""

        normalized = question.lower()

        if topic == "phone":
            return f"Ming House phone number. Customer follow-up: {question}"

        if topic == "delivery":
            return f"Ming House delivery information. Customer follow-up: {question}"

        if topic == "regular_hours":
            return f"Ming House business hours. Customer follow-up: {question}"

        if topic == "online_ordering":
            return f"Ming House online ordering. Customer follow-up: {question}"

        if topic == "payment_methods":
            return f"Ming House payment methods. Customer follow-up: {question}"

        return f"Ming House {topic}. Customer follow-up: {question}"

    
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



    def filter_context(self, menu_results: list[dict], info_results: list[dict], constraints: MenuConstraints | None = None, explicit_info_topics: set[str] | None = None,) -> tuple[list[dict], list[dict]]:
        """Filter the retrieved menu and restaurant information context to keep only the relevant results based on score thresholds."""

        has_menu_constraints = bool(
            constraints
            and (
                constraints.category is not None
                or constraints.group_type is not None
                or constraints.protein is not None
                or constraints.spicy is not None
                or constraints.min_price is not None
                or constraints.max_price is not None
                or constraints.size is not None
                or constraints.option is not None
                or constraints.menu_number is not None
                or constraints.dish_name is not None
                or constraints.exclude
                or constraints.persistent_exclude
                or constraints.similar_to is not None
            )
        )

        print(f"\n MENU SCORES")

        if has_menu_constraints:
            # Since constraints narrowed the retrieval already
            # Use a set min score to reject obvious bad matches
            menu_results = [
                result for result in menu_results
                if result.get("score", 0) >= 0.28
            ]

        else:
            # Normal filtering
            menu_results = self.filter_relative(
                menu_results, max_score_drop=0.1, min_score=0.28
            )


        print(f"INFO SCORES")
        if explicit_info_topics:
            info_results = [
                result
                for result in info_results
                if (
                    result.get("score", 0) >= 0.24
                    and self.normalize_info_topic(
                        str(
                            result.get("metadata", {}).get(
                                "topic",
                                ""
                            )
                        )
                    ) in explicit_info_topics
                )
            ]
        else:
            info_results = self.filter_relative(
                info_results,
                max_score_drop=0.12,
                min_score=0.24,
            )
        
        return menu_results, info_results

    def format_contexts(self, menu_results: list[dict], info_results: list[dict]) -> tuple[list[dict], list[dict]]:
        """Format the retrieved menu and restaurant information context."""

        menu_context = menu_parser.format_context(menu_results)
        information_context = information_parser.format_context(info_results)

        return menu_context, information_context
    

    def update_conversation_state(self, menu_results: list[dict], info_results: list[dict], is_follow_up: bool) -> None:
        """Update the active menu item based on the retrieved menu results
        Only save when the retrieval clearly points to one item"""

        # if is_follow_up:
        #     return

        # if not menu_results:
        #     return

        if menu_results:
            # 1. Update menu subject
            subject = self.update_menu_subject(menu_results)

            if subject is not None:
                self.active_menu_subject = subject

            # 2. Update exact item only when one item is retrieved/queried
            if len(menu_results) == 1:
                self.update_active_menu_item(menu_results)

            else:
                self.active_menu_item = None
                # return
        
        if info_results:
            self.update_active_info_topic(info_results)

            
        
    
    def update_active_info_topic(self, info_results: list[dict]) -> None:
        """Update the active restaurant info topic"""

        if not info_results:
            return
        
        topics = []

        for result in info_results:
            metadata = result.get("metadata", {})

            topic = metadata.get("topic")

            if topic:
                topics.append(self.normalize_info_topic(str(topic)))

        if not topics:
            return

        unique_topics = set(topics)

        # Clear only when retrieval points to multiple unrelated topics
        if len(unique_topics) != 1:
            # self.active_info_topic = None
            return

        self.active_info_topic = topics[0]



            


    def build_model_input(self, cleaned_question: str, menu_context: str, information_context: str, is_follow_up: bool) -> list[dict[str, str]]:
        """Build the input for the AI model based on the current question and retrieved context."""

        restaurant_time = self.get_restaurant_time()


        current_prompt = f"""
        
            Current Customer question: {cleaned_question}

            Current Ming House local date/time:
            {restaurant_time.strftime("%A, %B %d, %Y at %I:%M %p")}
        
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

    def update_menu_subject(self, menu_results: list[dict]) -> str | None:
        """Return a menu subject if all retrieved results are the same dish"""

        if not menu_results:
            return

        names = []

        for result in menu_results:
            metadata = result.get("metadata", {})
            name = str(metadata.get("name", "")).strip()

            if not name:
                continue

            names.append(name)

        if not names:
            return

        normalized_names = {
            self.normalize_menu_name(name) for name in names
        }

        if len(normalized_names) == 1:
            return names[0]

        return None
    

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
        self.active_menu_subject = None
        self.active_menu_item = None
        self.active_menu_constraints = None
        self.persistent_menu_preferences = None
        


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
    - exclude
    - persistent_exclude
    - spicy
    - min_price
    - max_price
    - size
    - option
    - menu_number
    - dish_name
    - similar_to

    Rules:
    - Use null when a scalar constraint is not present.
    - Use an empty list when there are no excluded.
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

    Follow-up Rules:
    - A property question is not a filtering constraint.
    - "Is it spicy?" -> spicy = null
    - "Is Shrimp with Lobster Sauce spicy?" -> spicy = null
    - "Show me spicy shrimp" -> spicy = true
    - "Show me non-spicy chicken" -> spicy = false

    Dish Name Rules:
    - dish_name should contain the full named dish when the customer refers to a specific dish.
    - Words such as "with", "w.", sauce names, vegetables, or preparation style are normally part of dish_name.
    - option is only for selectable variants/sides such as:
        French Fries, Pork Fried Rice, Shrimp Fried Rice, Chicken, Beef, Pint, Quart, etc.
    - "Shrimp with Lobster Sauce" -> dish_name = "Shrimp with Lobster Sauce", option = null
    - "Fried Half Chicken with Pork Fried Rice" -> dish_name = "Fried Half Chicken", option = "Pork Fried Rice"

    Exclusion Rules:
    - exclude contains temporary exclusions for the current menu search.
    - persistent_exclude contains longer-lived customer food preferences or restrictions.

    Use persistent_exclude when the customer describes something they generally
    do not eat, cannot eat, dislike, avoid, or are allergic to.

    - "I don't eat beef"
    -> persistent_exclude = ["beef"]

    - "I don't like broccoli"
    -> persistent_exclude = ["broccoli"]

    - "I'm allergic to peanuts"
    -> persistent_exclude = ["peanuts"]

    - "I avoid pork"
    -> persistent_exclude = ["pork"]

    Use exclude when the customer is only narrowing the current search.
    

    - "No lunch specials"
    -> exclude = ["lunch special"]

    - "Anything except shrimp fried rice"
    -> exclude = ["shrimp fried rice"]

    - "Show me chicken, but not the combination plates"
    -> exclude = ["combination plates"]

    Do not put the same exclusion in both fields.
    "No spicy dishes" should use spicy = false rather than either exclusion field.

    
    Similar to Rules:
    - dish_name is the dish the customer is directly asking about.
    - similar_to is the dish the customer wants alternatives or similar dishes to.

    Examples:
        "How much is General Tso's Chicken?"
        dish_name = "General Tso's Chicken"
        similar_to = null

        "What's similar to General Tso's Chicken?"
        dish_name = null
        similar_to = "General Tso's Chicken"

        "I like Sesame Chicken. What else should I try?"
        dish_name = null
        similar_to = "Sesame Chicken"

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

    

    def normalize_info_topic(self, topic: str) -> str:
        INFO_TOPIC_GROUPS = {
            "delivery": {
                "delivery",
                "delivery_radius",
                "delivery_time",
            },

            "ordering": {
                "phone_ordering",
                "online_ordering",
                "scheduled_orders",
            },

            "hours": {
                "regular_hours",
                "holiday_hours",
            },

            "payment": {
                "payment_methods",
                "minimum_order",
            },
        }

        for group, topics in INFO_TOPIC_GROUPS.items():
            if topic in topics:
                return group

        return topic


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

        # if constraints.exclude_categories:
        #     normalized_exclusions = [
        #         self.normalize_category(category)
        #         for category in constraints.exclude_categories
        #     ]

        #     normalized_exclusions = [
        #         category
        #         for category in normalized_exclusions
        #         if category is not None
        #     ]

        #     if normalized_exclusions:
        #         filters.append({
        #             "category": {
        #                 "$nin": normalized_exclusions
        #             }
                # })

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


    def matches_protein(self, result: dict, protein: str | None) -> bool:
        """Check whether a retrieved item contains the requested protein"""

        if protein is None:
            return True

        metadata = result.get("metadata", {})

        proteins = {
            p.strip().lower()
            for p in str(metadata.get("proteins", "")).split("|")
            if p.strip()
        }

        requested = protein.strip().lower()

        if requested == "seafood":
            seafood_proteins = {
                "seafood",
                "shrimp",
                "scallop",
                "lobster",
                "imitation crab meat",
                "crab",
            }

            return bool(proteins.intersection(seafood_proteins))

        return requested in proteins
    

    def matches_exclusions(self, result: dict, exclusions: list[str]) -> bool:
        """Check whether or not the item excludes what the user requested"""

        if not exclusions:
            return True

        metadata = result.get("metadata", {})

        name = self.normalize_menu_name(str(metadata.get("name", "")))

        category = self.normalize_category(str(metadata.get("category", ""))).strip().lower()
        normalized_category = category.strip().lower() if category else ""

        proteins = {
            protein.strip().lower()
            for protein in str(metadata.get("proteins", "")).split("|")
            if protein.strip()
        }     

        text = str(result.get("text", "")).lower()

        options = [
            line.strip()
            for line in text.splitlines()
            if line.strip().startswith("-")
        ]

        for exclusion in exclusions:
            normalized = exclusion.strip().lower()
            normalized_name = self.normalize_menu_name(exclusion)

            if normalized == normalized_category:
                return False

            if normalized == "seafood":
                seafood_proteins = {
                    "seafood",
                    "shrimp",
                    "scallop",
                    "lobster",
                    "imitation crab meat",
                    "crab",
                }

                if proteins.intersection(seafood_proteins):
                    return False

            elif normalized in proteins:
                if len(proteins) == 1:
                    return False
                
                protein_options = [
                    option for option in options
                    if any(protein in option for protein in proteins)
                ]

                if not protein_options:
                    return False

                valid_options = [
                    option for option in protein_options
                    if normalized not in option
                ]

                if not valid_options:
                    return False
                
                continue

            # If name has the exclusion
            if normalized_name in name:
                text = str(result.get("text", "")).lower()
                options = [
                            line.strip()
                            for line in text.splitlines()
                            if line.strip().startswith("-")
                        ]
                if not options:
                    return False
                
                # If there are variants WITHOUT the exclusion,
                # keep the result for variant filtering.
                valid_options = [
                    option
                    for option in options
                    if normalized not in option
                ]

                if not valid_options:
                    return False

        return True

    def filter_excluded_options(
        self,
        result: dict,
        exclusions: list[str],
    ) -> dict:
        """Remove individual size/option lines that conflict with exclusions."""

        if not exclusions:
            return result

        excluded = [
            exclusion.strip().lower()
            for exclusion in exclusions
        ]

        lines = str(result.get("text", "")).splitlines()

        filtered_lines = []

        for line in lines:

            stripped = line.strip()

            if stripped.startswith("-"):
                normalized_line = stripped.lower()

                if any(
                    exclusion in normalized_line
                    for exclusion in excluded
                ):
                    continue

            filtered_lines.append(line)

        updated = result.copy()
        updated["text"] = "\n".join(filtered_lines)

        return updated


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

            if not self.matches_exclusions(result, constraints.exclude):
                continue

            result = self.filter_excluded_options(result, constraints.exclude)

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


    def merge_menu_constraints(self, previous: MenuConstraints | None, current:MenuConstraints) -> MenuConstraints:
        """Merges the previous constraints with the current if following up"""

        if previous is None:
            return current

        merged = current.model_copy(deep=True)

        # Carry forward when current does not replace them
        persistent_fields = (
            "protein",
            "spicy"
        )

        fields = (
            "category",
            "group_type",
            "min_price",
            "max_price",
            "size",
            "option",
            "protein",
            "spicy"
        )

        for field in fields:
            if getattr(current, field) is None:
                setattr(merged, field, getattr(previous, field))

        # exclusions accumulate
        # merged.exclude = list({
        #     *previous.exclude,
        #     *current.exclude,
        # })

        return merged

    def get_explicit_info_topics(
        self,
        question: str,
    ) -> set[str]:
        """Return restaurant-info topics explicitly requested this turn."""

        q = question.lower()

        topics = set()

        if "phone" in q or "number" in q:
            topics.add("phone")

        if (
            "order over the phone" in q
            or "order by phone" in q
            or "online" in q
            or "doordash" in q
            or "schedule" in q
        ):
            topics.add("ordering")

        if "deliver" in q or "delivery" in q:
            topics.add("delivery")

        # The minimum_order document contains both delivery and payment
        # minimums, so retain it for explicit minimum questions.
        if "minimum" in q:
            topics.add("payment")

        if (
            "hours" in q
            or "open" in q
            or "close" in q
        ):
            topics.add("hours")

        if (
            "address" in q
            or "location" in q
            or "located" in q
        ):
            topics.add("address")

        if (
            "payment" in q
            or "credit card" in q
            or "debit card" in q
            or "cash" in q
        ):
            topics.add("payment")

        return topics

    def retrieve_similar_dishes(
        self,
        dish_name: str,
        top_k: int = 10,
    ) -> list[dict]:

        # 1. Find candidate records for the target dish
        target_results = menu_parser.retrieve(
            question=dish_name,
            top_k=5,
        )

        if not target_results:
            return []

        normalized_requested = self.normalize_menu_name(
            dish_name
        )

        # 2. Prefer an exact-name match as the canonical target
        target = next(
            (
                result
                for result in target_results
                if self.normalize_menu_name(
                    str(
                        result.get(
                            "metadata", {}
                        ).get("name", "")
                    )
                ) == normalized_requested
            ),
            target_results[0],
        )

        target_name = str(
            target.get(
                "metadata", {}
            ).get("name", dish_name)
        )

        # 3. Use the actual canonical menu record as the similarity query
        similarity_query = target.get(
            "text",
            target_name,
        )

        # 4. Retrieve semantic neighbors
        results = menu_parser.retrieve(
            question=similarity_query,
            top_k=top_k,
        )

        normalized_target = self.normalize_menu_name(
            target_name
        )

        # 5. Remove the target dish itself AND its bundle variants
        results = [
            result
            for result in results
            if normalized_target not in self.normalize_menu_name(
                str(
                    result.get(
                        "metadata", {}
                    ).get("name", "")
                )
            )
        ]

        return results

    def update_persistent_preferences(self, current: MenuConstraints) -> None:
        """Saves longer-lived customer preferences"""

        if self.persistent_menu_preferences is None:
            self.persistent_menu_preferences = MenuConstraints()

        # Add new exclusions
        if current.persistent_exclude:
            self.persistent_menu_preferences.persistent_exclude = list({
                *self.persistent_menu_preferences.persistent_exclude,
                *current.persistent_exclude
            })


        positive_values = set()

        if current.protein:
            positive_values.add(
                current.protein.strip().lower()
            )

        if current.category:
            positive_values.add(
                current.category.strip().lower()
            )

        if current.option:
            positive_values.add(
                current.option.strip().lower()
            )

        if current.dish_name:
            positive_values.add(
                self.normalize_menu_name(
                    current.dish_name
                )
            )

        # Remove persistent exclusions contradicted
        # by an explicit positive request.
        self.persistent_menu_preferences.persistent_exclude = [
            exclusion
            for exclusion
            in self.persistent_menu_preferences.persistent_exclude
            if (
                exclusion.strip().lower()
                not in positive_values
                and self.normalize_menu_name(exclusion)
                not in positive_values
            )
        ]



    def apply_persistent_preferences(self, constraints: MenuConstraints) -> MenuConstraints:
        """Apply persistent customer preferences to a menu request"""

        if self.persistent_menu_preferences is None:
            return constraints

        merged = constraints.model_copy(deep=True)

        merged.exclude = list({
            *self.persistent_menu_preferences.persistent_exclude,
            *merged.exclude    
        })

        return merged

    def get_restaurant_time(self) -> datetime:
        """Return the current time"""

        return datetime.now(ZoneInfo("America/New_York"))

    def lunch_available(self) -> bool:
        """Return whether lunch is current available"""

        now = self.get_restaurant_time()
        return now.time() < time(15, 0)


    def apply_availability_rules(self, results: list[dict]) -> list[dict]:
        """Remove menu items that are not available"""

        if self.lunch_available():
            return results

        return [
            result for result in results
            if result.get("metadata", {}).get("category") != "Lunch Special"
        ]

    def explicitly_requests_lunch(
        self,
        constraints: MenuConstraints | None,
    ) -> bool:
        """Return whether the customer explicitly requested a lunch item."""

        if constraints is None:
            return False

        category = self.normalize_category(constraints.category)

        if category == "Lunch Special":
            return True

        menu_number = re.sub(
            r"\s+",
            "",
            constraints.menu_number or "",
        ).upper()

        return bool(re.fullmatch(r"L\d+", menu_number))

    def should_filter_unavailable(
        self,
        constraints: MenuConstraints | None,
    ) -> bool:
        return not self.explicitly_requests_lunch(constraints)

    def apply_business_rules(self, results: list[dict], constraints: MenuConstraints | None) -> list[dict]:

        results = self.apply_availability_rules(results, constraints)

        return results
    
    
        
    def ask(self, question: str) -> str:
        """Send a customer question to the AI assistant and return the response."""


        # 1. Validate
        cleaned_question = self.validate_question(question)

        deterministic_answer = self.answer_deterministic_policy_question(
            cleaned_question
        )
        if deterministic_answer is not None:
            self.save_turn(cleaned_question, deterministic_answer)
            return deterministic_answer

        # 2. Determine whether this is a follow up question (depends on conversation memory)
        is_follow_up = self.is_follow_up_question(cleaned_question)        

        route = self.route_question(cleaned_question)

        is_constraint_improvement = False

        if is_follow_up and route in {"menu", "both"}:
            is_constraint_improvement = self.is_menu_constraint_improvement(cleaned_question)


        current_constraints = None

        if route in {"menu", "both"}:
            current_constraints = self.extract_menu_constraints(cleaned_question)

        starts_new_broad_search = self.starts_new_broad_menu_search(
            cleaned_question,
            current_constraints,
        )

        if starts_new_broad_search:
            is_follow_up = False
            is_constraint_improvement = False

        if current_constraints is not None:
            self.update_persistent_preferences(current_constraints)
        
        has_explicit_menu_subject = bool(current_constraints and 
                                         (current_constraints.menu_number 
                                          or current_constraints.dish_name
                                          or current_constraints.similar_to
                                          or current_constraints.category
                                          or current_constraints.group_type))


        if has_explicit_menu_subject:
            self.active_menu_subject = None
            self.active_menu_item = None


        # if has_explicit_menu_subject:
        #     retrieval_query = cleaned_question

        # else:
        #     retrieval_query = self.build_retrieval_query(cleaned_question, is_follow_up)

        explicit_info_topics = self.get_explicit_info_topics(
            cleaned_question
        )



        if has_explicit_menu_subject or explicit_info_topics or (route in {"menu", "both"} and not is_constraint_improvement):
            retrieval_query = cleaned_question
        else:
            retrieval_query = self.build_retrieval_query(
                cleaned_question,
                is_follow_up,
            )

        

        if is_follow_up and not has_explicit_menu_subject:
            if self.active_menu_item or self.active_menu_subject:
                route = self.route_menu_follow_up(cleaned_question)
            elif self.active_info_topic and not explicit_info_topics:
                route = "info"
        
        
        if (
            not is_follow_up
            and route in {"menu", "both"}
        ):
            self.active_menu_subject = None
            self.active_menu_item = None

        

        # 5. Extract menu constraints when retrieval is needed
        menu_where = None
        constraints = None

        if current_constraints is not None:
            if is_constraint_improvement and not has_explicit_menu_subject:
                constraints = self.merge_menu_constraints(previous=self.active_menu_constraints, current=current_constraints)

            else:
                # New menu search
                constraints = current_constraints
                
            constraints = self.apply_persistent_preferences(constraints)
            
        if constraints is not None:
            menu_where = self.build_menu_where(constraints)

            
        print("\n--- CURRENT MENU CONSTRAINTS ---")
        print(current_constraints)

        print("\n--- EFFECTIVE MENU CONSTRAINTS ---")
        print(constraints)

        print("\n--- CHROMA WHERE ---")
        print(menu_where)

        # 6. Retrieve candidates
        # menu_results, info_results = self.retrieve_context(retrieval_query, route, menu_where, menu_top_k=15 if constraints else 5)
        if constraints and constraints.similar_to:

            menu_results = self.retrieve_similar_dishes(
                constraints.similar_to,
                top_k=15,
            )

            info_results = []

        else:
            menu_results, info_results = self.retrieve_context(
                retrieval_query,
                route,
                menu_where,
                menu_top_k=15 if constraints else 5,
            )

            
        # 7. Apply non-Chroma constraints
        if constraints is not None:
            menu_results = self.apply_menu_constraints(menu_results, constraints)

        if self.should_filter_unavailable(constraints):
            menu_results = self.apply_availability_rules(menu_results)

        # 8. Apply context filtering
        filtered_menu_results, filtered_info_results = self.filter_context(menu_results, info_results, constraints, explicit_info_topics)

        

        # 10. Update conversation state
        self.update_conversation_state(filtered_menu_results, filtered_info_results, is_follow_up)

        # Named dishes can retrieve multiple category versions. Preserve the
        # named subject so a later "How much is it?" performs fresh retrieval.
        self.preserve_explicit_dish_subject(
            constraints,
            filtered_menu_results,
        )

        # print("\n--- STATE AFTER UPDATE ---")
        # print("MENU SUBJECT:", self.active_menu_subject)
        # print("MENU ITEM:", self.active_menu_item)
        # print("INFO TOPIC:", self.active_info_topic)

        if constraints is not None:
            self.active_menu_constraints = constraints

        # 9. Debug
        if DEBUG:
            self.debug_query(question=question,
                followup=is_follow_up,
                active_menu=self.active_menu_item,
                active_topic=self.active_info_topic,
                route=route,
                rewritten_query=retrieval_query,
                menu_results=menu_results,
                filtered_menu=filtered_menu_results,
                info_results=info_results,
                filtered_info=filtered_info_results)
        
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
