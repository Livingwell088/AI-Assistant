
import json
from pathlib import Path
from typing import Any

import numpy as np

from .client import create_client
from .prompts import SYSTEM_PROMPT


INFO_JSON = Path("data/restaurant/restaurant_info.json")
INDEX_PATH = Path("data/restaurant/info_index.json")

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


# def chunk_json(infos: dict[str, Any]) -> list[dict[str, Any]]:
#     """Split the document by chunks"""

#     chunks: list[dict[str, Any]] = []

#     for faq in infos.get("faq", []):
#         question = faq.get("question")
#         answer = faq.get("answer")
#         topic = faq.get("topic", "general")

#         if not question or not answer:
#             continue

#         chunks.append(
#             {
#                 "source": "faq",
#                 "topic": topic,
#                 "title": question,
#                 "text": (
#                     f"Question: {question}\n"
#                     f"Answer: {answer}"
#                 ),
#                 "metadata": faq,
#             }
#         )

#     # Hours
#     hours = infos.get("hours", {})

#     regular_hours = hours.get("regular", {})

#     if regular_hours:
#         regular_hours_text = "\n".join(
#             f"{day}: {time}"
#             for day, time in regular_hours.items()
#         )

#         chunks.append(
#             {
#                 "source": "hours",
#                 "topic": "regular_hours",
#                 "title": "Regular business hours",
#                 "text": (
#                     "Ming House regular business hours:\n"
#                     f"{regular_hours_text}"
#                 ),
#                 "metadata": regular_hours,
#             }
#         )

#     holiday_hours = hours.get("holidays", {})

#     if holiday_hours:
#         holiday_hours_text = "\n".join(
#             f"{holiday}: {status}"
#             for holiday, status in holiday_hours.items()
#         )

#         chunks.append(
#             {
#                 "source": "hours",
#                 "topic": "holiday_hours",
#                 "title": "Holiday hours",
#                 "text": (
#                     "Ming House holiday hours:\n"
#                     f"{holiday_hours_text}"
#                 ),
#                 "metadata": holiday_hours,
#             }
#         )

#     # Restaurant Information
#     restaurant = infos.get("restaurant_info", {})

#     for key, value in restaurant.items():
#         chunks.append(
#             {
#                 "source": "restaurant_info",
#                 "topic": key,
#                 "title": key.replace("_", " ").title(),
#                 "text": (
#                     f"Ming House {key.replace('_', ' ')}: "
#                     f"{value}"
#                 ),
#                 "metadata": {
#                     "field": key,
#                     "value": value,
#                 },
#             }
#         )

#     return chunks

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


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float],
) -> float:
    """Measure how semantically similar two vectors are."""
    a = np.array(vector_a)
    b = np.array(vector_b)

    return float(
        np.dot(a, b) /
        (np.linalg.norm(a) * np.linalg.norm(b))
    )


def build_index(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Create an embedding for each item"""

    if not chunks:
        raise ValueError("Cannot build an index from an empty chunk list")

    texts = []

    for chunk in chunks:
        text = chunk.get("text")

        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Chunk is missing valid text: {chunk}")

        texts.append(text.strip())

    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=texts
    )

    if len(response.data) != len(chunks):
        raise RuntimeError("The number of returned embeddings did not match the number of menu items")

    return [
        {
            "text": chunk["text"],
            "metadata": {
                "source": chunk.get("source"),
                "topic": chunk.get("topic"),
                "title": chunk.get("title"),
                "data": chunk.get("metadata"),
            },
            "embedding": embedding_result.embedding,
        }
        for chunk, embedding_result in zip(
            chunks, 
            response.data
        )
    ]

def save_index(index: list[dict[str, Any]]) -> None:
    """Save the generated index"""

    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(index), encoding="utf-8")


def load_index() -> list[dict[str, Any]]:
    """Load the index"""

    if not INDEX_PATH.exists():
        raise FileNotFoundError(
            f"INDEX JSON not found: {INDEX_PATH.resolve()}"
        )
    
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))

    if not isinstance(index, list):
        raise ValueError("The index JSON must contain a list of indexes")

    return index


def create_embedding(text: str) -> list[float]:
    """Convert customer query into a numerical vector."""


    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text
    )

    return response.data[0].embedding


def retrieve(
        question: str,
        index: list[dict[str, Any]],
        top_k: int = 5
) -> list[dict[str, Any]]:
    """Return the menu items most similar to the question"""
    question_embedding = create_embedding(question)

    results = []

    for item in index:
        score = cosine_similarity(question_embedding, item["embedding"])

        results.append(
            {
                "text": item["text"],
                "metadata": item["metadata"],
                "score": score
            }
        )

    results.sort(
        key = lambda result: result["score"],
        reverse=True
    )

    return results[:top_k]


def format_context(results: list[dict[str, Any]]) -> str:
    """Convert the retrieved information to into prompt context"""

    context_blocks = []

    for result in results:
        metadata = result["metadata"]

        context_blocks.append(
            "\n".join(
                [
                    f"Source: {metadata["source"]}",
                    f"Topic: {metadata["topic"]}",
                    f"Title: {metadata["title"]}",
                    f"Data: {metadata["data"]}"
                ]
            )
        )

    return "\n\n---\n\n".join(context_blocks)


def generate_answer(
        question: str,
        results: list[dict[str, Any]]
) -> str:
    """Generate an answer using only retrieve menu item information"""

    context = format_context(results)

    response = client.responses.create(
        model="gpt-4.1-mini",
        instructions=SYSTEM_PROMPT,
        input = f"""
    Customer question: {question}

    Menu Context: {context}
"""
    )

    return response.output_text  

def main():

    if not INDEX_PATH.exists():
        document = load_json()
        chunks = chunk_json(document)
        index = build_index(chunks)
        save_index(index)

        # print(f"Indexed {len(index)} menu records.")
        # print(f"Saved index to: {INDEX_PATH}")

        # if index:
        #     print("\nFirst indexed document:")
        #     print(index[0]["text"])
        #     print(
        #         "\nEmbedding dimensions:",
        #         len(index[0]["embedding"]),
        #     )

        print(f"Created {len(chunks)} chunks.")

        for number, chunk in enumerate(chunks, start=1):
            print("\n" + "=" * 60)
            print(f"CHUNK {number}")
            print(f"Source: {chunk['source']}")
            print(f"Topic: {chunk['topic']}")
            print(f"Title: {chunk['title']}")
            print("Text:")
            print(chunk["text"])


            
    # else:
    #     index = load_index()

    #     # question = "Do you deliver?"
    #     # results = retrieve(
    #     #     question=question,
    #     #     index=index,
    #     #     top_k=5
    #     # )

    #     # for result in results:
    #     #     print(result["metadata"].keys())

    #     # print(results[0]["metadata"])

    #     # answer = generate_answer(
    #     #     question=question,
    #     #     results=results
    #     # )


    #     index = load_index()
        
    #     print("Type 'Exit' to quit and close the assistant.")

    #     while True:
    #         question = input("\nSearch menu: ").strip()

    #         if question.lower() in ["exit", "quit", "close"]:
    #             break

    #         if not question:
    #             continue

    #         top_k = 5

    #         results = retrieve(
    #             question=question,
    #             index=index,
    #             top_k=top_k
    #         )

    #         answer = generate_answer(
    #             question=question,
    #             results=results
    #         )

    #         print("\nAssistant: ")
    #         print(answer)

    # print(chunks)


if __name__ == "__main__":
    main()











