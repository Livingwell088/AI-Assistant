import pytest

from ming_house_ai import api


def test_cors_origins_default_to_local_development(monkeypatch) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    assert api.cors_origins() == list(api.LOCAL_CORS_ORIGINS)


def test_cors_origins_parse_production_hosts(monkeypatch) -> None:
    monkeypatch.setenv(
        "CORS_ORIGINS",
        " https://minghousema.com/, https://www.minghousema.com ",
    )

    assert api.cors_origins() == [
        "https://minghousema.com",
        "https://www.minghousema.com",
    ]


@pytest.mark.parametrize("value", ["", "  ,  ", "*"])
def test_cors_origins_reject_unsafe_configuration(monkeypatch, value: str) -> None:
    monkeypatch.setenv("CORS_ORIGINS", value)

    with pytest.raises(ValueError):
        api.cors_origins()
