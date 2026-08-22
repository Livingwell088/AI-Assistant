from ming_house_ai import chroma_store


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def get_collection(self, *, name: str, **kwargs: object) -> object:
        self.calls.append(("get", name))
        return object()

    def get_or_create_collection(self, *, name: str, **kwargs: object) -> object:
        self.calls.append(("get_or_create", name))
        return object()


def test_runtime_collection_access_is_read_only(monkeypatch) -> None:
    client = FakeClient()
    monkeypatch.setattr(chroma_store, "create_chroma_client", lambda: client)

    chroma_store.get_menu_collection()
    chroma_store.get_info_collection()

    assert client.calls == [
        ("get", chroma_store.MENU_COLLECTION_NAME),
        ("get", chroma_store.INFO_COLLECTION_NAME),
    ]


def test_indexing_collection_access_can_create(monkeypatch) -> None:
    client = FakeClient()
    monkeypatch.setattr(chroma_store, "create_chroma_client", lambda: client)

    chroma_store.get_or_create_menu_collection()
    chroma_store.get_or_create_info_collection()

    assert client.calls == [
        ("get_or_create", chroma_store.MENU_COLLECTION_NAME),
        ("get_or_create", chroma_store.INFO_COLLECTION_NAME),
    ]
