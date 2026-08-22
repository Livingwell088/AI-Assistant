
import json
from pathlib import Path
from typing import Any
from dotenv import load_dotenv

import numpy as np

from .chroma_store import get_info_collection, get_or_create_info_collection

from .client import create_client
from .prompts import SYSTEM_PROMPT


INFO_JSON = Path("data/restaurant/restaurant_info.json")
INDEX_PATH = Path("data/restaurant/info_index.json")

load_dotenv()
client = create_client()


def load_json() -> dict[str, Any]:
    """Read the JSON file."""

    if not INFO_JSON.exists():
        raise FileNotFoundError(
            f"Information JSON not found: {INFO_JSON.resolve()}"
        )

    records = json.loads(INFO_JSON.read_text(encoding="utf-8"))

    if not isinstance(records, dict):
        raise ValueError("The information JSON must contain a list of records")

    return records


def format_value(value: Any) -> str:
    """Convert JSON values into readable text for embeddings."""

    if isinstance(value, list):
        formatted_items = []

        for item in value:
            if isinstance(item, dict):
                formatted_item = ", ".join(
                    f"{key.replace('_', ' ')}: {item_value}"
                    for key, item_value in item.items()
                )
                formatted_items.append(formatted_item)
            else:
                formatted_items.append(str(item))

        return "\n".join(formatted_items)

    if isinstance(value, dict):
        return "\n".join(
            f"{key.replace('_', ' ').title()}: {item_value}"
            for key, item_value in value.items()
        )

    return str(value)

def chunk_json(infos: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert restaurant information into embedding-ready chunks."""

    chunks: list[dict[str, Any]] = []

    # FAQ: one chunk per question
    for faq in infos.get("faq", []):
        topic = faq.get("topic", "general")
        question = faq.get("question")
        answer = faq.get("answer")

        if not question or not answer:
            continue

        readable_topic = topic.replace("_", " ")

        chunks.append(
            {
                "source": "faq",
                "topic": topic,
                "title": question,
                "text": (
                    f"Ming House {readable_topic} information.\n"
                    f"Question: {question}\n"
                    f"Answer: {answer}"
                ),
                "metadata": faq,
            }
        )

    # Hours
    hours = infos.get("hours", {})

    regular_hours = hours.get("regular", {})

    if regular_hours:
        regular_text = "\n".join(
            f"{day}: {hours_text}"
            for day, hours_text in regular_hours.items()
        )

        chunks.append(
            {
                "source": "hours",
                "topic": "regular_hours",
                "title": "Regular Business Hours",
                "text": (
                    "Ming House regular opening and closing hours:\n"
                    f"{regular_text}"
                ),
                "metadata": regular_hours,
            }
        )

    holiday_hours = hours.get("holidays", {})

    if holiday_hours:
        holiday_text = "\n".join(
            f"{holiday}: {hours_text}"
            for holiday, hours_text in holiday_hours.items()
        )

        chunks.append(
            {
                "source": "hours",
                "topic": "holiday_hours",
                "title": "Holiday Hours",
                "text": (
                    "Ming House holiday opening and closing hours:\n"
                    f"{holiday_text}"
                ),
                "metadata": holiday_hours,
            }
        )

    # Restaurant information: one chunk per field
    restaurant = infos.get("restaurant_info", {})

    for key, value in restaurant.items():
        if value is None or value == "" or value == []:
            continue

        readable_title = key.replace("_", " ").title()
        readable_value = format_value(value)

        chunks.append(
            {
                "source": "restaurant_info",
                "topic": key,
                "title": readable_title,
                "text": (
                    f"Ming House {readable_title}:\n"
                    f"{readable_value}"
                ),
                "metadata": {
                    "field": key,
                    "value": value,
                },
            }
        )

    # Menu information: one chunk per menu category/rule
    for menu_info in infos.get("menu_information", []):
        topic = menu_info.get("topic")
        title = menu_info.get("title")
        text = menu_info.get("text")

        if not topic or not title or not text:
            continue

        chunks.append(
            {
                "source": "menu_information",
                "topic": topic,
                "title": title,
                "text": (
                    f"Ming House {title} menu information.\n"
                    f"{text}"
                ),
                "metadata": menu_info,
            }
        )

    # Dish descriptions: one chunk per dish type
    for description in infos.get("dish_descriptions", []):
        dish = description.get("dish")
        text = description.get("text")

        if not dish or not text:
            continue

        topic = (
            dish.lower()
            .replace(" ", "_")
            .replace("-", "_")
        )

        chunks.append(
            {
                "source": "dish_description",
                "topic": topic,
                "title": dish,
                "text": (
                    f"What is {dish}?\n"
                    f"{dish} description: {text}"
                ),
                "metadata": description,
            }
        )

    return chunks



def format_context(results: list[dict[str, Any]]) -> str:
    """Convert the retrieved Chroma information to into prompt context"""

    # context_blocks = []

    # for result in results:
    #     metadata = result["metadata"]

    #     context_blocks.append(
    #         "\n".join(
    #             [
    #                 f"Source: {metadata["source"]}",
    #                 f"Topic: {metadata["topic"]}",
    #                 f"Title: {metadata["title"]}",
    #                 f"Data: {metadata["data"]}"
    #             ]
    #         )
    #     )

    # return "\n\n---\n\n".join(context_blocks)

    return "\n\n---\n\n".join(
        result["text"]
        for result in results
    )


"""ChromaDB"""

def create_document_id(item: dict[str, Any], position: int) -> str:
    """Create a stable unique ID for each information item"""

    number = item.get("number")

    if number:
        normalized_number = str(number).strip().replace(" ", "-")
        return f"info-{normalized_number}-{position}"

    return f"info-item-{position}"


def item_to_text(item: dict) -> str:
    """Convert a grouped information item into embedding text"""

    parts = [
        # f"Source: {item.get("source")}",
        # f"Topic: {item.get("topic")}",
        # f"Title: {item.get("title")}",
        # f"Text: {item.get("text")}"

        f"Source: {item.get('source')}",
        f"Topic: {item.get('topic')}",
        f"Title: {item.get('title')}",
        f"Text: {item.get('text')}"
    ]

    return "\n".join(parts)


def item_to_metadata(item: dict[str, Any]) -> dict[str, Any]:
    """Convert a grouped information item into Chroma-compatable metadata"""

    return {
        "source": str(item.get("source") or ""),
        "topic": str(item.get("topic") or ""),
        "title": str(item.get("title") or ""),
        "text": str(item.get("text") or "")

    }


def build_menu_collection(
        items: list[dict[str, Any]]
) -> int:
    """Store grouped menu items in Chroma"""

    collection = get_or_create_info_collection()

    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict[str, Any]] = []

    for position, item in enumerate(items):
        ids.append(
            create_document_id(
                item=item, position=position
            )
        )
        documents.append(item_to_text(item))
        metadatas.append(item_to_metadata(item))

    if not ids:
        raise ValueError("No menu items were provided for indexing")


    texts = documents


    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=texts,
    )

    embeddings = [
        result.embedding
        for result in response.data
    ]

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )
    

    return len(ids)


def retrieve(
        question: str,
        top_k: int = 5
) -> list[dict[str, Any]]:
    """Return the information most similar to the question"""

    if not question.strip():
        return []

    collection = get_info_collection()
    collection_count = collection.count()

    if collection_count == 0:
        raise RuntimeError(
            "The Chroma info collection is empty"
            "Build the info collection before retrieving"
        )

    result_count = min(top_k, collection_count)

    response = collection.query(
            query_texts = [question],
            n_results=result_count,
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )
    
    documents = response.get("documents")
    metadatas = response.get("metadatas")
    distances = response.get("distances")

    if not documents or not metadatas or not distances:
        return []

    results: list[dict[str, Any]] = []

    for document, metadata, distance in zip(
        documents[0],
        metadatas[0],
        distances[0]
    ):
        if document is None or metadata is None:
            continue

        results.append(
            {
                "text": document,
                "metadata": metadata,
                "distance": float(distance),
                "score": 1.0 - float(distance)
            }
        )

    return results


def main():
    print("MAIN")
    
    print("Loading JSON...")
    document = load_json()

    print(f"Loaded {len(document)} rows")

    print("Grouping...")
    chunks = chunk_json(document)

    print(f"Grouped into {len(chunks)} items")

    print("Building Chroma collection...")
    indexed_count = build_menu_collection(chunks)

    print("Done building.")

    collection = get_info_collection()

    print(f"Indexed {indexed_count} menu records.")
    print(f"Collection contains: {collection.count()} records")
    

if __name__ == "__main__":
    main()











