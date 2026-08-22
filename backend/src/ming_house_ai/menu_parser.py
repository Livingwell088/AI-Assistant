from collections import defaultdict
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
import pandas as pd
import json
import numpy as np

from typing import Any

from .chroma_store import get_menu_collection, get_or_create_menu_collection


from .client import create_client
from .prompts import SYSTEM_PROMPT


MENU_FILE_PATH = Path("data/menu/menu.csv")
MENU_JSON = Path("data/menu/menu.json")
INDEX_PATH = Path("data/menu/menu_index.json")
load_dotenv()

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

def group_menu_items(
        items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Group menu rows that represent different sizes of the same item"""

    grouped: dict[
        tuple[str | None, str | None, str | None],
        list[dict[str, Any]]
    ] = defaultdict(list)

    for item in items:
        key = (
            item.get("number"),
            item.get("name"),
            item.get("category")
        )

        grouped[key].append(item)

    items: list[dict[str, Any]] = []

    for (number, name, category), variants in grouped.items():
        variants = sorted(
            variants,
            key=lambda item: str(item.get("id") or "")
        )

        proteins: set[str] = set()

        for variant in variants:
            current_protein = variant.get("protein")

            if not current_protein:
                continue

            for protein in str(current_protein).split("|"):
                normalized = protein.strip().lower()

                if normalized:
                    proteins.add(normalized)


        items.append(
            {
                "number": number,
                "name": name,
                "category": category,
                "spicy": any(
                    bool(variant.get("spicy")) for variant in variants
                ),
                "available": any(
                    bool(variant.get("available")) for variant in variants
                ),
                "proteins": sorted(proteins),
                "sizes": [
                    {
                        "id": variant.get("id"),
                        "size": variant.get("size"),
                        "price": variant.get("price"),
                        "available": variant.get("available"),
                    }
                    for variant in variants
                ]
            }
        )
    return items


def chunk_json(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """ Split the document by each item"""

    return group_menu_items(items)



def item_to_text(item: dict) -> str:
    """Convert a grouped menu item into embedding text"""

    # size = item.get("size")
    spicy = "Yes" if item.get("spicy") else "No"

    proteins = item.get("proteins", [])

    protein_text = (
        ", ".join(proteins)
        if proteins else "None"
    )

    parts = [
        f"Menu number: {item.get('number')}",
        f"Name: {item.get('name')}",
        f"Category: {item.get('category')}",
        f"Proteins: {protein_text}",
        f"Spicy: {spicy}",
        "Available sizes and prices:"
    ]

    for variant in item.get("sizes", []):

        size = variant.get("size")
        price = variant.get("price")
        protein = variant.get("protein")

        variant_text = ""

        if size:
            variant_text = (f"- {size}: ${price:.2f}")

        else:
            variant_text = (f"- Price: ${price:.2f}")

        if protein:
            variant_text += f" | Protein: {protein}"

        parts.append(variant_text)

    return "\n".join(parts)


CATEGORY_RULES = {
    "Chef's Specialties": (
        "Served with a side of white rice."
    ),
    "Lunch Special": (
        "Served with pork fried rice and a choice of "
        "one egg roll or one can of soda."
    ),
    "Special Combination Plates": (
        "Served with pork fried rice and one egg roll."
    ),
    "Poultry": (
        "Served with a side of white rice."
    ),
    "Seafood": (
        "Served with a side of white rice."
    ),
}

def format_context(results: list[dict[str, Any]]) -> str:
    """Convert retrieved Chroma documents into prompt context"""

    context_blocks = []

    for result in results:
        text = result.get("text")
        metadata = result.get("metadata")

        category = metadata.get("category") if metadata else None
        serving_rule = CATEGORY_RULES.get(category)

        lines = [text]

        if serving_rule:
            lines.append(f"Serving rule: {serving_rule}")

        context_blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(
        context_blocks
    )




"""ChromaDB"""
def create_document_id(item: dict[str, Any], position: int) -> str:
    """Create a stable unique ID for a grouped menu item."""

    number = item.get("number")

    if number:
        normalized_number = str(number).strip().replace(" ", "-")
        return f"menu-{normalized_number}-{position}"

    return f"menu-item-{position}"


def item_to_metadata(item: dict[str, Any]) -> dict[str, Any]:
    """Convert a grouped menu item into Chroma-compatible metadata"""

    prices = [
        variant.get("price")
        for variant in item.get("sizes", []) if variant.get("price") is not None
    ]

    proteins = item.get("proteins", [])
    proteins_text = "|".join(proteins)

    return {
        "number": str(item.get("number") or ""),
        "name": str(item.get("name") or ""),
        "category": str(item.get("category") or ""),
        "proteins": proteins_text,
        "spicy": bool(item.get("spicy", False)),
        "available": bool(item.get("available", True)),
        "min_price": min(prices) if prices else 0.0,
        "max_price": max(prices) if prices else 0.0,
    }

def build_menu_collection(
        items: list[dict[str, Any]]
) -> int:
    """Store grouped menu items in Chroma."""

    collection = get_or_create_menu_collection()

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

    # print(f"Creating embeddings for {len(texts)} documents...")

    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=texts,
    )

    embeddings = [
        result.embedding
        for result in response.data
    ]

    # print(f"Created {len(embeddings)} embeddings")
    # print(f"Embedding dimensions: {len(embeddings[0])}")

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )
    

    # print("Upsert completed")

    # print("Upsert completed")

    return len(ids)

def retrieve(
        question: str,
        top_k: int = 5,
        where: dict | None = None
) -> list[dict[str, Any]]:
    """Return the menu items most similar to the question"""

    if not question.strip():
        return []

    collection = get_menu_collection()
    collection_count = collection.count()

    if collection_count == 0:
        raise RuntimeError(
            "The Chroma menu collection is empty. "
            "Build the menu collection before retrieving."
        )

    result_count = min(top_k, collection_count)

    query_args = {
        "query_texts": [question],
        "n_results": result_count,
        "include": [
            "documents",
            "metadatas",
            "distances"
        ]
    }

    if where:
        query_args["where"] = where

    response = collection.query(
        **query_args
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



def main() -> None:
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

    collection = get_menu_collection()

    print(f"Indexed {indexed_count} menu records.")
    print(f"Collection contains: {collection.count()} records")


if __name__ == "__main__":
    main()

















