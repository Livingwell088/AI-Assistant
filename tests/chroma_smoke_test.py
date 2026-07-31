import chromadb


def main() -> None:
    print("Connecting to Chroma server...")

    client = chromadb.HttpClient(
        host="localhost",
        port=8000,
    )

    print("Heartbeat:", client.heartbeat())

    collection = client.get_or_create_collection(
        name="smoke_test"
    )

    print("Before upsert")

    collection.upsert(
        ids=["item-1"],
        documents=["Pork egg roll"],
        embeddings=[[0.1, 0.2, 0.3]],
    )

    print("After upsert")
    print("Count:", collection.count())


if __name__ == "__main__":
    main()