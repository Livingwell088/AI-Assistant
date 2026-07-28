from pathlib import Path

import pandas as pd

MENU_FILE_PATH = Path("data/menu/menu.csv")


def load_menu() -> pd.DataFrame:
    """Load the menu from Ming House Menu CSV file into a DataFrame."""
    if not MENU_FILE_PATH.exists():
        raise FileNotFoundError(f"Menu file not found at {MENU_FILE_PATH}. Please ensure the file exists.")

    menu = pd.read_csv(MENU_FILE_PATH)

    print(menu)

    if menu.empty:
        raise ValueError("Menu file is empty. Please ensure the menu CSV has data.")

    return menu


def inspect_menu() -> None:
    """Print basic info about the menu dataset."""

    menu = load_menu()

    print("\nMenu Columns:")
    print(menu.columns.tolist())

    print("\nNumber of rows:")
    print(len(menu))

    print("\nFirst 5 records:")
    print(menu.head().to_string())

    print("\nMissing values by column:")
    print(menu.isna().sum())

    print("\nColumn data types:")
    print(menu.dtypes)
    





if __name__ == "__main__":
    inspect_menu()




