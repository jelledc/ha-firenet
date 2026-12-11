"""HTTP client for the Firenet cloud (www.rika-firenet.com)."""

from __future__ import annotations

import html
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import aiohttp
from yarl import URL

from .errors import FirenetAuthError, FirenetConnectionError
from .status import StoveStatus

BASE_URL = "https://www.rika-firenet.com"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)

# Where Firenet's HTML pages send a visitor whose session is gone.
_LOGIN_PAGES = frozenset({"/web/", "/web/login"})

# A stove link on /web/summary: <a href="/web/stove/{id}" ...>{name}</a>.
# The neighbouring /web/edit/{id} link is deliberately not matched.
_STOVE_LINK = re.compile(r'href="/web/stove/(\d+)"[^>]*>([^<]*)<')


class _RevisionOutdated(Exception):
    """Another writer changed the controls since they were read."""


@dataclass(frozen=True)
class Stove:
    """A stove registered on the Firenet account."""

    id: str
    name: str


class FirenetClient:
    """Talks to the Firenet cloud on behalf of one account.

    The session must be dedicated to this client: Firenet authenticates with a
    `connect.sid` cookie kept in the session's cookie jar.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
        base_url: str = BASE_URL,
    ) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._base_url = URL(base_url)

    async def login(self) -> None:
        """Log in. Firenet always answers 302; the redirect target tells the outcome."""
        try:
            response = await self._session.post(
                self._base_url / "web" / "login",
                data={"email": self._email, "password": self._password},
                allow_redirects=False,
                timeout=REQUEST_TIMEOUT,
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FirenetConnectionError(f"Login request failed: {err}") from err

        location = URL(response.headers.get("Location", "")).path
        if response.status == 302 and location == "/web/summary":
            return
        if response.status == 302 and location == "/web/login":
            raise FirenetAuthError("Firenet rejected the email or password")
        raise FirenetConnectionError(
            f"Unexpected login response: {response.status} to {location!r}"
        )

    async def _request(
        self, method: str, url: URL, **kwargs: Any
    ) -> aiohttp.ClientResponse:
        """Send a request; if Firenet ended the session, log in again once and repeat.

        Whether the session is gone is only ever decided from Firenet's answer
        (a 401, or a redirect to the login page), never from the cookie.
        """
        response = await self._send(method, url, **kwargs)
        if not _session_gone(response):
            return response
        await self.login()
        response = await self._send(method, url, **kwargs)
        if _session_gone(response):
            raise FirenetConnectionError(
                f"{url.path} still refused the session after logging in again"
            )
        return response

    async def _send(
        self, method: str, url: URL, **kwargs: Any
    ) -> aiohttp.ClientResponse:
        try:
            return await self._session.request(
                method,
                url,
                allow_redirects=False,
                timeout=REQUEST_TIMEOUT,
                **kwargs,
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FirenetConnectionError(f"{url.path} request failed: {err}") from err

    async def list_stoves(self) -> list[Stove]:
        """List the account's stoves from the links on the summary page."""
        response = await self._request("GET", self._base_url / "web" / "summary")
        try:
            if response.status != 200:
                raise FirenetConnectionError(
                    f"Unexpected summary response: {response.status}"
                )
            page = await response.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FirenetConnectionError(f"Summary request failed: {err}") from err

        stoves: dict[str, Stove] = {}
        for stove_id, name in _STOVE_LINK.findall(page):
            stoves.setdefault(stove_id, Stove(stove_id, html.unescape(name).strip()))
        return list(stoves.values())

    async def get_status(self, stove_id: str) -> StoveStatus:
        """Read the stove's current state."""
        response = await self._request(
            "GET",
            self._base_url / "api" / "client" / stove_id / "status",
            # Some clients saw a cache serve stale state without this.
            params={"nocache": str(int(time.time()))},
        )
        try:
            if response.status != 200:
                raise FirenetConnectionError(
                    f"Unexpected status response: {response.status}"
                )
            body = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise FirenetConnectionError(f"Status request failed: {err}") from err
        if not isinstance(body, dict):
            raise FirenetConnectionError("Status response is not a JSON object")
        return StoveStatus.from_json(body)

    async def set_controls(self, stove_id: str, changes: Mapping[str, Any]) -> None:
        """Change only the given controls; every other control keeps its value.

        Firenet replaces the whole controls object and locks it by `revision`,
        so the controls are re-read right before the write. If another writer
        got in between ("Revision N is outdated!"), it is tried once more.
        """
        try:
            await self._write_controls(stove_id, changes)
        except _RevisionOutdated:
            try:
                await self._write_controls(stove_id, changes)
            except _RevisionOutdated as err:
                raise FirenetConnectionError(str(err)) from err

    async def _write_controls(self, stove_id: str, changes: Mapping[str, Any]) -> None:
        current = await self.get_status(stove_id)
        controls = {**current.controls, **changes}
        response = await self._request(
            "POST",
            self._base_url / "api" / "client" / stove_id / "controls",
            json=controls,
        )
        try:
            body = await response.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FirenetConnectionError(f"Controls request failed: {err}") from err
        if response.status == 200 and "OK" in body:
            return
        if "is outdated" in body:
            raise _RevisionOutdated(body.strip())
        raise FirenetConnectionError(
            f"Firenet refused the controls: {response.status} {body[:100]!r}"
        )


def _session_gone(response: aiohttp.ClientResponse) -> bool:
    """Firenet's two ways of saying "log in first"."""
    if response.status == 401:
        return True
    location = URL(response.headers.get("Location", "")).path
    return response.status == 302 and location in _LOGIN_PAGES
