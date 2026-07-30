import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
import pandas as pd
import json
import numpy as np

from typing import Any


from .client import create_client
from .prompts import SYSTEM_PROMPT


MENU_FILE_PATH = Path("data/menu/menu.csv")
MENU_JSON = Path("data/menu/menu.json")
INDEX_PATH = Path("data/menu/menu_index.json")
# load_dotenv()

client = create_client()


def load_json() -> list[dict[str, Any]]:
    """Read the JSON file."""

    if not MENU_JSON.exists():
        raise FileNotFoundError(
            f"Menu JSON not found: {MENU_JSON.resolve()}"
        )

    records = json.loads(MENU_JSON.read_text(encoding="utf-8"))

    if not isinstance(records, list):
        raise ValueError("The menu JSON must contain a list of records")

    return records


def chunk_json(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """ Split the document by each item"""

    # for i in text:
    #     print(i)

    # return [item for item in items]
    return items



def item_to_text(item: dict) -> str:
    size = item.get("size")
    spicy = "Yes" if item.get("spicy") else "No"

    parts = [
        f"Menu number: {item.get('number')}",
        f"Name: {item.get('name')}",
        f"Category: {item.get('category')}",
        f"Price: ${item.get('price'):.2f}",
        f"Spicy: {spicy}",
    ]

    if size:
        parts.append(f"Size: {size}")

    return "\n".join(parts)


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


def build_index(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Create an embedding for each item
    """
    index = []

    texts = [
        item_to_text(item) for item in items
    ]

    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=texts
    )

    if len(response.data) != len(items):
        raise RuntimeError("The number of returned embeddings did not match the number of menu items")

    return [
        {
            "text": text,
            "metadata": item,
            "embedding": embedding_result.embedding,
        }
        for item, text, embedding_result in zip(
            items,
            texts, 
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
    """Convert the retrieved menu items into prompt context"""

    context_blocks = []

    for result in results:
        metadata = result["metadata"]

        context_blocks.append(
            "\n".join(
                [
                    f"Name: {metadata['name']}",
                    f"Menu number: {metadata['number']}",
                    f"Size: {metadata.get('size')}",
                    f"Category: {metadata['category']}",
                    f"Price: ${metadata['price']:.2f}",
                    f"Spicy: {'Yes' if metadata['spicy'] else 'No'}",
                    f"Available: {'Yes' if metadata['available'] else 'No'}",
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




def main() -> None:
    print("MAIN")

    
    if not INDEX_PATH.exists():
        document = load_json()
        chunks = chunk_json(document)
        index = build_index(chunks)
        save_index(index)


        print(f"Indexed {len(index)} menu records.")
        print(f"Saved index to: {INDEX_PATH}")

        if index:
            print("\nFirst indexed document:")
            print(index[0]["text"])
            print(
                "\nEmbedding dimensions:",
                len(index[0]["embedding"]),
            )

    else:
        index = load_index()

        print("Type 'Exit' to quit and close the assistant.")

        while True:
            question = input("\nSearch menu: ").strip()

            if question.lower() in ["exit", "quit", "close"]:
                break

            if not question:
                continue

            top_k = 5

            results = retrieve(
                question=question,
                index=index,
                top_k=top_k
            )

            answer = generate_answer(
                question=question,
                results=results
            )

            print("\nAssistant: ")
            print(answer)

            # print("\nTOP {top_k} matches:")

            # for result in results:
            #     metadata = result["metadata"]

            #     print(
            #     f"\nScore: {result['score']:.4f}"
            #     f"\nName: {metadata['name']}"
            #     f"\nNumber: {metadata['number']}"
            #     f"\nSize: {metadata.get('size')}"
            #     f"\nPrice: ${metadata['price']:.2f}"
            # )


if __name__ == "__main__":
    main()

















