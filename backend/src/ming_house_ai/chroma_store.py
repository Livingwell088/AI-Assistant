import os
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from dotenv import find_dotenv, load_dotenv

load_dotenv()

CHROMA_PATH = Path("data/chroma")
MENU_COLLECTION_NAME = "ming_house_menu"
INFO_COLLECTION_NAME = "ming_house_info"

openai_embedding_function = OpenAIEmbeddingFunction(
    api_key_env_var="OPENAI_API_KEY",
    model_name="text-embedding-3-small",
)

def create_chroma_client() -> chromadb.PersistentClient:
    """Create a local persistent Chroma client (Now in Docker)"""

    # CHROMA_PATH.mkdir(parents=True, exist_ok=True)

    # return chromadb.PersistentClient(
    #         path=str(CHROMA_PATH)
    #     )

    client = chromadb.HttpClient(
        host=os.getenv("CHROMA_HOST", "localhost"),
        port=int(os.getenv("CHROMA_PORT", "8000"))
    )

    client.heartbeat()
    return client

    

def get_menu_collection() -> Collection:
    """Return the Ming House menu collection"""

    client = create_chroma_client()
    # client.delete_collection(MENU_COLLECTION_NAME)

    return client.get_or_create_collection(
        name=MENU_COLLECTION_NAME,
        embedding_function=openai_embedding_function,
        configuration={
            "hnsw": {
                "space": "cosine"
            }
        }
    )

def reset_menu_collection() -> None:

    client = create_chroma_client()

    try:
        client.delete_collection(MENU_COLLECTION_NAME)
    except Exception:
        pass


def get_info_collection() -> Collection:
    """Return the Ming House Information collection"""

    client = create_chroma_client()

    return client.get_or_create_collection(
        name=INFO_COLLECTION_NAME,
        embedding_function=openai_embedding_function,
        configuration={
            "hnsw": {
                "space": "cosine"
            }
        }
    )


def reset_info_collection() -> None:

    client = create_chroma_client()

    try:
        client.delete_collection(INFO_COLLECTION_NAME)
    except Exception:
        pass


def main():
    reset_menu_collection()
    get_menu_collection()

if __name__ == "__main__":
    main()
