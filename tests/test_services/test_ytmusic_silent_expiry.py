"""A library fetch that comes back empty because the session went stale.

Stale cookies make YouTube answer as an anonymous visitor. ytmusicapi turns
that into an empty result — no exception — so the renewal in ``_call`` never
fires, and the add-to-playlist picker said "No playlists found" for an
account that has plenty (the sidebar still showed its startup-era list).
An empty answer is checked against the account menu, renewed once when the
session is signed out, and reported as a failure when it cannot be renewed.
"""

from __future__ import annotations

from unittest.mock import MagicMock

from tests.conftest import make_ytmusic_service

CHANNEL = "UCa1b2c3d4e5f6g7h8i9j0k1"
PLAYLISTS = [{"playlistId": "PL1", "title": "One", "count": "3"}]


class _Client:
    """A client whose library is empty and whose account menu says who it is."""

    def __init__(self, playlists: list[dict] | None = None, account: str | None = "Londo"):
        self.playlists = PLAYLISTS if playlists is None else playlists
        self.account = account
        self.library_calls = 0
        self.account_calls = 0

    def get_library_playlists(self, limit: int | None = 25) -> list[dict]:
        self.library_calls += 1
        return list(self.playlists)

    def get_account_info(self) -> dict:
        self.account_calls += 1
        if self.account is None:
            # What ytmusicapi raises for a signed-out account menu.
            raise KeyError("Unable to find 'header' using path ['actions', 0, ...]")
        return {"accountName": self.account, "channelHandle": "@x"}


def _service(client, *, renew=True, replacement=None):
    """Service whose current client is *client*; renewal yields *replacement*."""
    manager = MagicMock()
    manager.try_auto_refresh.return_value = renew
    replacement = _Client() if replacement is None else replacement
    manager.create_bound_client.return_value = (replacement, CHANNEL)
    svc = make_ytmusic_service(_ytm=client, _auth_manager=manager)
    svc._client_identities[client] = CHANNEL
    return svc, manager, replacement


class TestEmptyLibrary:
    async def test_a_signed_in_empty_library_is_believed(self):
        empty = _Client(playlists=[])
        svc, manager, _ = _service(empty)

        assert await svc.get_library_playlists(limit=None) == []
        assert empty.library_calls == 1
        assert empty.account_calls == 1
        manager.try_auto_refresh.assert_not_called()

    async def test_a_stale_session_is_renewed_and_the_fetch_retried(self):
        stale = _Client(playlists=[], account=None)
        svc, manager, replacement = _service(stale)

        assert await svc.get_library_playlists(limit=None) == PLAYLISTS
        manager.try_auto_refresh.assert_called_once_with(CHANNEL)
        assert stale.library_calls == 1
        assert replacement.library_calls == 1

    async def test_an_unrenewable_stale_session_is_reported_as_a_failure(self):
        stale = _Client(playlists=[], account=None)
        svc, manager, replacement = _service(stale, renew=False)

        assert await svc.get_library_playlists(limit=None) is None
        manager.try_auto_refresh.assert_called_once_with(CHANNEL)
        assert stale.library_calls == 1
        assert replacement.library_calls == 0

    async def test_a_library_with_playlists_never_checks_the_session(self):
        client = _Client()
        svc, manager, _ = _service(client)

        assert await svc.get_library_playlists(limit=None) == PLAYLISTS
        assert client.account_calls == 0
        manager.try_auto_refresh.assert_not_called()

    async def test_without_an_auth_manager_the_empty_answer_stands(self):
        empty = _Client(playlists=[])
        svc = make_ytmusic_service(_ytm=empty, _auth_manager=None)

        assert await svc.get_library_playlists(limit=None) == []
        assert empty.account_calls == 0


class TestInvalidateClient:
    def test_dropping_the_client_rebuilds_it_from_the_sign_in_files(self):
        old = _Client()
        fresh = _Client()
        manager = MagicMock()
        manager.create_bound_client.return_value = (fresh, CHANNEL)
        svc = make_ytmusic_service(_ytm=old, _auth_manager=manager)

        svc.invalidate_client()

        assert svc._ytm is None
        assert svc.client is fresh
        manager.create_bound_client.assert_called_once_with(user=None)
