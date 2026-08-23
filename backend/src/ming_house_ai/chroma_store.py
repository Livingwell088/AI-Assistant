import os

import chromadb
from chromadb.errors import NotFoundError
from chromadb.api.models.Collection import Collection
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from dotenv import load_dotenv

load_dotenv()

MENU_COLLECTION_NAME = "ming_house_menu"
INFO_COLLECTION_NAME = "ming_house_info"

openai_embedding_function = OpenAIEmbeddingFunction(
    api_key_env_var="OPENAI_API_KEY",
    model_name="text-embedding-3-small",
)

def create_chroma_client():
    """Create a Chroma Cloud client or fall back to local Docker Chroma."""

    api_key = os.getenv("CHROMA_API_KEY")
    if api_key:
        # A key scoped to one Cloud database can resolve its tenant/database
        # from the identity endpoint. Avoid explicit tenant validation because
        # a least-privilege read-only key cannot access tenant admin metadata.
        client = chromadb.CloudClient(api_key=api_key)
    else:
        client = chromadb.HttpClient(
            host=os.getenv("CHROMA_HOST", "localhost"),
            port=int(os.getenv("CHROMA_PORT", "8000")),
        )

    client.heartbeat()
    return client

    

def get_menu_collection() -> Collection:
    """Return the existing menu collection for runtime queries."""

    client = create_chroma_client()
    return client.get_collection(
        name=MENU_COLLECTION_NAME,
        embedding_function=openai_embedding_function,
    )


def get_or_create_menu_collection() -> Collection:
    """Return or create the menu collection for explicit indexing jobs."""

    client = create_chroma_client()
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
    except NotFoundError:
        pass


def get_info_collection() -> Collection:
    """Return the existing information collection for runtime queries."""

    client = create_chroma_client()
    return client.get_collection(
        name=INFO_COLLECTION_NAME,
        embedding_function=openai_embedding_function,
    )


def get_or_create_info_collection() -> Collection:
    """Return or create the information collection for indexing jobs."""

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
    except NotFoundError:
        pass


