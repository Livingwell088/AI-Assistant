import os
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

DOCUMENT_PATH = Path("tests/handbook.txt")


def load_document() -> str:
    """Read the source document."""
    return DOCUMENT_PATH.read_text(encoding="utf-8")


def chunk_text(text: str) -> list[str]:
    """
    Split the document into smaller searchable pieces.

    This simple example treats each paragraph as one chunk.
    Real applications usually use token-aware chunking.
    """
    return [
        paragraph.strip()
        for paragraph in text.split("\n\n")
        if paragraph.strip()
    ]


def create_embedding(text: str) -> list[float]:
    """Convert text into a numerical vector."""
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text,
    )

    return response.data[0].embedding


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


def build_index(chunks: list[str]) -> list[dict]:
    """
    Create an embedding for every chunk.

    In a real application, these embeddings would usually be saved
    in a vector database instead of recreated every time.
    """
    index = []

    for chunk in chunks:
        print(chunk)
        embedding = create_embedding(chunk)

        index.append(
            {
                "text": chunk,
                "embedding": embedding,
            }
        )

    return index


def retrieve(
    question: str,
    index: list[dict],
    top_k: int = 2,
) -> list[dict]:
    """Find the chunks most similar to the user's question."""
    question_embedding = create_embedding(question)

    scored_chunks = []

    for item in index:
        score = cosine_similarity(
            question_embedding,
            item["embedding"],
        )

        scored_chunks.append(
            {
                "text": item["text"],
                "score": score,
            }
        )

    scored_chunks.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return scored_chunks[:top_k]


def generate_answer(
    question: str,
    retrieved_chunks: list[dict],
) -> str:
    """Generate an answer grounded in retrieved context."""
    context = "\n\n".join(
        chunk["text"]
        for chunk in retrieved_chunks
    )

    response = client.responses.create(
        model="gpt-5-mini",
        instructions=(
            "Answer the user's question using only the supplied context. "
            "If the context does not contain the answer, say that the "
            "handbook does not provide that information."
        ),
        input=f"""
Context:
{context}

Question:
{question}
""",
    )

    return response.output_text


def main() -> None:
    document = load_document()
    chunks = chunk_text(document)
    index = build_index(chunks)

    # print(document)
    # print(chunks)
    # print(index)

    # while True:
    #     question = input("\nQuestion: ").strip()

    #     if question.lower() in {"exit", "quit"}:
    #         break

    #     results = retrieve(
    #         question=question,
    #         index=index,
    #         top_k=2,
    #     )

    #     print("\nRetrieved chunks:")

    #     for result in results:
    #         print(
    #             f"- Score: {result['score']:.3f} | "
    #             f"{result['text']}"
    #         )

    #     answer = generate_answer(
    #         question=question,
    #         retrieved_chunks=results,
    #     )

    #     print(f"\nAnswer: {answer}")


if __name__ == "__main__":
    main()