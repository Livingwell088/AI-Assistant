from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest

from ming_house_ai.api import SessionCapacityError, SessionStore


class FakeAssistant:
    def __init__(self) -> None:
        self.history: list[str] = []

    def ask(self, message: str) -> str:
        self.history.append(message)
        return message

    def clear_history(self) -> None:
        self.history.clear()


def make_store(*, ttl: float = 60, capacity: int = 10):
    now = [0.0]
    store = SessionStore(
        FakeAssistant,
        ttl_seconds=ttl,
        max_sessions=capacity,
        clock=lambda: now[0],
    )
    return store, now


def test_sessions_are_isolated_and_reused() -> None:
    store, _ = make_store()

    with store.use(None, create=True) as (first_id, first):
        first.ask("first customer")
    with store.use(None, create=True) as (second_id, second):
        second.ask("second customer")
    with store.use(first_id, create=True) as (reused_id, reused):
        assert reused.history == ["first customer"]

    assert first_id != second_id
    assert reused_id == first_id
    assert second.history == ["second customer"]


def test_unknown_client_session_id_is_replaced_by_server_id() -> None:
    store, _ = make_store()

    with store.use("client-chosen-id", create=True) as (session_id, _):
        assert session_id != "client-chosen-id"


def test_resetting_one_session_does_not_reset_another() -> None:
    store, _ = make_store()

    with store.use(None, create=True) as (first_id, first):
        first.ask("first")
    with store.use(None, create=True) as (_, second):
        second.ask("second")
    with store.use(first_id, create=False) as (_, first):
        first.clear_history()

    assert first.history == []
    assert second.history == ["second"]


def test_expired_session_is_removed() -> None:
    store, now = make_store(ttl=10)

    with store.use(None, create=True) as (expired_id, _):
        pass
    now[0] = 11
    with store.use(None, create=True):
        pass

    with pytest.raises(KeyError):
        with store.use(expired_id, create=False):
            pass


def test_capacity_evicts_least_recently_used_session() -> None:
    store, now = make_store(capacity=2)

    with store.use(None, create=True) as (oldest_id, _):
        pass
    now[0] = 1
    with store.use(None, create=True) as (newer_id, _):
        pass
    now[0] = 2
    with store.use(None, create=True):
        pass

    with pytest.raises(KeyError):
        with store.use(oldest_id, create=False):
            pass
    with store.use(newer_id, create=False):
        pass


def test_different_sessions_can_be_used_concurrently() -> None:
    store, _ = make_store()
    with store.use(None, create=True) as (first_id, _):
        pass
    with store.use(None, create=True) as (second_id, _):
        pass

    barrier = Barrier(2)

    def use_session(session_id: str) -> str:
        with store.use(session_id, create=False):
            barrier.wait(timeout=2)
            return session_id

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(use_session, (first_id, second_id)))

    assert results == [first_id, second_id]


def test_same_session_requests_are_serialized() -> None:
    store, _ = make_store()
    with store.use(None, create=True) as (session_id, _):
        pass

    first_entered = Event()
    release_first = Event()
    second_entered = Event()

    def first_request() -> None:
        with store.use(session_id, create=False):
            first_entered.set()
            assert release_first.wait(timeout=2)

    def second_request() -> None:
        assert first_entered.wait(timeout=2)
        with store.use(session_id, create=False):
            second_entered.set()

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(first_request)
        second = executor.submit(second_request)
        assert first_entered.wait(timeout=2)
        assert not second_entered.wait(timeout=0.1)
        release_first.set()
        first.result(timeout=2)
        second.result(timeout=2)

    assert second_entered.is_set()


def test_capacity_rejects_new_session_when_all_sessions_are_active() -> None:
    store, _ = make_store(capacity=1)

    with store.use(None, create=True):
        with pytest.raises(SessionCapacityError):
            with store.use(None, create=True):
                pass
