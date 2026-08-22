import argparse

from . import information_parser, menu_parser
from .chroma_store import (
    get_info_collection,
    get_menu_collection,
    reset_info_collection,
    reset_menu_collection,
)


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
    args = parse_args()

    if args.target in {"menu", "all"}:
        print(f"Menu index complete: {index_menu()} records")

    if args.target in {"information", "all"}:
        print(
            "Information index complete: "
            f"{index_information()} records"
        )


if __name__ == "__main__":
    main()
