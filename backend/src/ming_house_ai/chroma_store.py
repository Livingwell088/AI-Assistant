import os
from threading import Lock

import chromadb
from chromadb.api.client import Client
from chromadb.errors import NotFoundError
from chromadb.api.models.Collection import Collection
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from dotenv import load_dotenv

load_dotenv()

MENU_COLLECTION_NAME = "ming_house_menu"
INFO_COLLECTION_NAME = "ming_house_info"
_cloud_client_init_lock = Lock()

openai_embedding_function = OpenAIEmbeddingFunction(
    api_key_env_var="OPENAI_API_KEY",
    model_name="text-embedding-3-small",
)

def _create_scoped_cloud_client(api_key: str):
    """Create a scoped Cloud client without its unsupported admin preflight."""

    tenant = os.getenv("CHROMA_TENANT")
    database = os.getenv("CHROMA_DATABASE")
    if not tenant or not database:
        raise RuntimeError(
            "CHROMA_TENANT and CHROMA_DATABASE are required when "
            "CHROMA_API_KEY is set"
        )

    # Chroma 1.5.9 always validates the tenant through an admin endpoint while
    # constructing a client. Scoped Cloud keys can query their database but
    # receive 403 from that admin-only preflight. Skip only that existence
    # check; every subsequent collection operation remains server-authorized.
    with _cloud_client_init_lock:
        original_validation = Client._validate_tenant_database
        Client._validate_tenant_database = lambda self, tenant, database: None
        try:
            return chromadb.CloudClient(
                api_key=api_key,
                tenant=tenant,
                database=database,
            )
        finally:
            Client._validate_tenant_database = original_validation


def create_chroma_client():
    """Create a Chroma Cloud client or fall back to local Docker Chroma."""

    api_key = os.getenv("CHROMA_API_KEY")
    if api_key:
        client = _create_scoped_cloud_client(api_key)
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


