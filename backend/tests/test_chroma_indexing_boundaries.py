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


def test_cloud_client_is_used_when_api_key_is_configured(monkeypatch) -> None:
    calls: list[dict[str, str]] = []
    client = FakeClient()
    client.heartbeat = lambda: None
    monkeypatch.setenv("CHROMA_API_KEY", "test-key")
    monkeypatch.setenv("CHROMA_TENANT", "test-tenant")
    monkeypatch.setenv("CHROMA_DATABASE", "test-database")
    monkeypatch.setattr(
        chroma_store.chromadb,
        "CloudClient",
        lambda **kwargs: calls.append(kwargs) or client,
    )

    assert chroma_store.create_chroma_client() is client
    assert calls == [
        {
            "api_key": "test-key",
            "tenant": "test-tenant",
            "database": "test-database",
        }
    ]
    assert chroma_store.Client._validate_tenant_database is not None


def test_cloud_client_requires_tenant_and_database(monkeypatch) -> None:
    monkeypatch.setenv("CHROMA_API_KEY", "test-key")
    monkeypatch.delenv("CHROMA_TENANT", raising=False)
    monkeypatch.delenv("CHROMA_DATABASE", raising=False)

    try:
        chroma_store.create_chroma_client()
    except RuntimeError as exc:
        assert "CHROMA_TENANT and CHROMA_DATABASE" in str(exc)
    else:
        raise AssertionError("Expected incomplete cloud configuration to fail")


def test_cloud_admin_preflight_patch_is_restored_on_failure(monkeypatch) -> None:
    monkeypatch.setenv("CHROMA_API_KEY", "test-key")
    monkeypatch.setenv("CHROMA_TENANT", "test-tenant")
    monkeypatch.setenv("CHROMA_DATABASE", "test-database")
    original = chroma_store.Client._validate_tenant_database
    monkeypatch.setattr(
        chroma_store.chromadb,
        "CloudClient",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("client failed")),
    )

    try:
        chroma_store.create_chroma_client()
    except RuntimeError as exc:
        assert str(exc) == "client failed"
    else:
        raise AssertionError("Expected client construction to fail")

    assert chroma_store.Client._validate_tenant_database is original


def test_local_http_client_remains_the_default(monkeypatch) -> None:
    calls: list[dict[str, object]] = []
    client = FakeClient()
    client.heartbeat = lambda: None
    monkeypatch.delenv("CHROMA_API_KEY", raising=False)
    monkeypatch.setenv("CHROMA_HOST", "127.0.0.1")
    monkeypatch.setenv("CHROMA_PORT", "8123")
    monkeypatch.setattr(
        chroma_store.chromadb,
        "HttpClient",
        lambda **kwargs: calls.append(kwargs) or client,
    )

    assert chroma_store.create_chroma_client() is client
    assert calls == [{"host": "127.0.0.1", "port": 8123}]
