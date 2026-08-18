from pathlib import Path

import pandas as pd


MENU_FILE_PATH = Path("data/menu/menu.csv")
MENU_JSON = Path("data/menu/menu.json")

# REQUIRED_COLUMNS = {
#     'Id', 'Number', 'Name', 'Size', 'Category', 'Price', 'Spicy', 'Protein'
# }

REQUIRED_COLUMNS = {
    "id",
    "number",
    "name",
    "size",
    "category",
    "price",
    "spicy",
    "protein",
}

def load_menu() -> pd.DataFrame:
    """Load and validate the Ming House menu csv"""

    if not MENU_FILE_PATH.exists():
        raise FileNotFoundError(f"Raw menu file not found: {MENU_FILE_PATH.resolve()}")

    menu = pd.read_csv(
        MENU_FILE_PATH,
    )

    print("Loaded columns:", menu.columns.tolist())
    print(menu.head())

    missing_columns = REQUIRED_COLUMNS - set(menu.columns)

    if missing_columns:
        raise ValueError(f"Menu is missing required columns: {sorted(missing_columns)}")


    if menu.empty:
        raise ValueError(f"Menu is empty")

    return menu

def clean_text_column(series: pd.Series) -> pd.Series:
    """Trim whitespace and convert empty text to missing values."""

    return (series.astype("string")
            .str.strip()
            .replace("", pd.NA))


def clean_menu(menu: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize the menu dataset."""

    cleaned = menu.copy()

    cleaned = cleaned.rename(
        columns = {
            'Id': "id",
             'Number': "number", 
             'Name': "name", 
             'Size': "size", 
             'Category': "category", 
             'Price': "price", 
             'Spicy': "spicy",
             "Protein": "protein"
        }
    )

    for column in ["number", "name", "size", "category", "protein"]:
        cleaned[column] = clean_text_column(cleaned[column])

    cleaned["price"] = pd.to_numeric(
        cleaned["price"],
        errors="coerce",
    )

    cleaned["spicy"] = (
        pd.to_numeric(cleaned["spicy"], errors="coerce")
        .fillna(0)
        .astype(int)
        .astype(bool)
    )

    cleaned["available"] = True

    cleaned = cleaned[ 
        ["id",
            "number",
            "name",
            "size",
            "category",
            "price",
            "spicy",
            "protein",
            "available"]
    ]

    return cleaned


def validate_menu(menu: pd.DataFrame) -> None:
    """Raise an error when the cleaned menu contains invalid records."""
    errors: list[str] = []

    duplicate_ids = menu[menu["id"].duplicated(keep=False)]

    if not duplicate_ids.empty:
        errors.append(
            f"Duplicate Ids found: "
            f"{duplicate_ids['id'].unique().tolist()}"
        )

    missing_names = menu[menu["name"].isna()]

    if not missing_names.empty:
        errors.append(
            f"Missing Names found: "
            f"{len(missing_names)} records are missing a name"
        )

    missing_numbers = menu[menu["number"].isna()]
    
    if not missing_numbers.empty:
        errors.append(
            f"Missing Numbers found: "
            f"{len(missing_numbers)} records are missing a number"
        )

    missing_categories = menu[menu["category"].isna()]
    
    if not missing_categories.empty:
        errors.append(
            f"Missing Categories found: "
            f"{len(missing_categories)} records are missing a category"
        )

    invalid_prices = menu[menu["price"].isna() | menu["price"] <= 0]
        
    if not invalid_prices.empty:
        errors.append(
            f"Invalid Price found: "
            f"{len(invalid_prices)} records have invalid pricing"
        )

    exact_duplicates = menu.duplicated(
        subset=["number", "name", "size", "price"],
        keep=False,
    )

    if exact_duplicates.any():
        errors.append(
            f"{exact_duplicates.sum()} records appear to be exact duplicates"
        )

    if errors:
        formatted_errors = "\n- ".join(errors)
        raise ValueError(
            f"Menu Validation failed: \n- {formatted_errors}"
        )


def save_clean_menu(menu: pd.DataFrame) -> None:
    """Save the cleaned menu as CSV and JSON."""

    MENU_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)

    menu.to_csv(
        MENU_FILE_PATH,
        index=False
    )

    menu.to_json(
        MENU_JSON,
        orient="records",
        indent=2,
        force_ascii=False
    )


def print_summary(menu: pd.DataFrame) -> None:
    """Print a summary of the cleaned menu"""

    print("\nMenu cleaning completed.")
    print(f"Total records: {len(menu)}")
    print(f"Categories: {menu['category'].nunique()}")
    print(f"Spicy items: {menu['spicy'].sum()}")
    print(f"Items with sizes: {menu['size'].notna().sum()}")
    print(f"Items without sizes: {menu['size'].isna().sum()}")

    print("\nItems by category:")
    print(
        menu.groupby("category")
        .size()
        .sort_values(ascending=False)
        .to_string()
    )

    print(f"\nCreated: {MENU_FILE_PATH}")
    print(f"Created: {MENU_JSON}")



# def create_embedding()




def main() -> None:
    raw_menu = load_menu()
    cleaned_menu = clean_menu(raw_menu)

    validate_menu(cleaned_menu)
    save_clean_menu(cleaned_menu)
    print_summary(cleaned_menu)


if __name__ == "__main__":
    main()
    
