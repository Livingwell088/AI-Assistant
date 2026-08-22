from pydantic import BaseModel, Field


class MenuConstraints(BaseModel):
    category: str | None = None
    group_type: str | None = None

    protein: str | None = None
    spicy: bool | None = None

    exclude: list[str] = Field(default_factory=list)
    persistent_exclude: list[str] = Field(default_factory=list)

    min_price: float | None = None
    max_price: float | None = None

    size: str | None = None
    option: str | None = None
    menu_number: str | None = None
    dish_name: str | None = None

    similar_to: str | None = None
    

