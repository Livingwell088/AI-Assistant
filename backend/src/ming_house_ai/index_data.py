import argparse
import logging
import os
import time

from . import information_parser, menu_parser
from .chroma_store import (
    get_info_collection,
    get_menu_collection,
    reset_info_collection,
    reset_menu_collection,
)


logger = logging.getLogger(__name__)


def index_menu() -> int:
    """Replace the menu index from the complete menu source file."""

    chunks = menu_parser.chunk_json(menu_parser.load_json())
    if not chunks:
        raise RuntimeError("Menu source produced no indexable records")

    reset_menu_collection()
    indexed_count = menu_parser.build_menu_collection(chunks)
    stored_count = get_menu_collection().count()
    if stored_count != indexed_count:
        raise RuntimeError(
            f"Menu index verification failed: indexed {indexed_count}, "
            f"stored {stored_count}"
        )

    return stored_count


def index_information() -> int:
    """Replace the restaurant-information index from its source file."""

    chunks = information_parser.chunk_json(information_parser.load_json())
    if not chunks:
        raise RuntimeError("Information source produced no indexable records")

    reset_info_collection()
    indexed_count = information_parser.build_menu_collection(chunks)
    stored_count = get_info_collection().count()
    if stored_count != indexed_count:
        raise RuntimeError(
            f"Information index verification failed: indexed {indexed_count}, "
            f"stored {stored_count}"
        )

    return stored_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Rebuild Chroma indexes after menu or restaurant source data changes."
        )
    )
    parser.add_argument(
        "target",
        choices=("menu", "information", "all"),
        help="Index to rebuild",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="%(asctime)s level=%(levelname)s logger=%(name)s %(message)s",
    )
    args = parse_args()

    if args.target in {"menu", "all"}:
        started_at = time.perf_counter()
        logger.info("index_start target=menu")
        count = index_menu()
        logger.info(
            "index_complete target=menu records=%d duration_ms=%d",
            count,
            round((time.perf_counter() - started_at) * 1_000),
        )

    if args.target in {"information", "all"}:
        started_at = time.perf_counter()
        logger.info("index_start target=information")
        count = index_information()
        logger.info(
            "index_complete target=information records=%d duration_ms=%d",
            count,
            round((time.perf_counter() - started_at) * 1_000),
        )


if __name__ == "__main__":
    main()
