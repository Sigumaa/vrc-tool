from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal, Protocol, cast

import httpx

from .models import Friend, User

BASE_URL = "https://api.vrchat.cloud/api/1"
DEFAULT_USER_AGENT = "VRChatFriendCLI/0.1 (+contact-needed)"
TwoFactorMethod = Literal["emailOtp", "totp", "otp"]
TWO_FACTOR_LABELS: Mapping[TwoFactorMethod, str] = {
    "emailOtp": "メールで送信された認証コードを入力してください",
    "totp": "認証アプリのTOTPコードを入力してください",
    "otp": "認証アプリのOTPコードを入力してください",
}
TWO_FACTOR_ENDPOINTS: Mapping[str, str] = {
    "emailOtp": f"{BASE_URL}/auth/twofactorauth/emailotp/verify",
    "totp": f"{BASE_URL}/auth/twofactorauth/totp/verify",
}


class TwoFactorCodeProvider(Protocol):
    def __call__(
        self, method: TwoFactorMethod, instruction: str
    ) -> str:  # pragma: no cover - protocol definition
        """Return the verification code for the given method."""


class VRChatError(Exception):
    """Raised when the VRChat API returns an error or unexpected response."""


class VRChatClient:
    def __init__(
        self,
        *,
        user_agent: str | None = None,
        timeout: float = 30.0,
        code_provider: TwoFactorCodeProvider | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        agent = (user_agent or DEFAULT_USER_AGENT).strip()
        if not agent:
            agent = DEFAULT_USER_AGENT
        headers = {"User-Agent": agent, "Accept": "application/json"}
        if client is None:
            self._client = httpx.Client(base_url=BASE_URL, headers=headers, timeout=timeout)
            self._owns_client = True
        else:
            client.headers.update(headers)
            self._client = client
            self._owns_client = False
        self._code_provider = code_provider

    def __enter__(self) -> VRChatClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def authenticate(self, username: str, password: str) -> User:
        response = self._request(
            "GET",
            "/auth/user",
            auth=httpx.BasicAuth(username, password),
        )
        user = User.from_payload(response.json())
        if user.requires_two_factor:
            if self._code_provider is None:
                raise VRChatError(
                    "二要素認証が有効なためコード入力が必要です。"
                    "--non-interactive モードでは実行できません。"
                )
            self._handle_two_factor(user.requires_two_factor)
            user = self.get_current_user()
        return user

    def get_current_user(self) -> User:
        response = self._request("GET", "/auth/user")
        return User.from_payload(response.json())

    def fetch_all_friends(
        self,
        *,
        include_online: bool = True,
        include_offline: bool = True,
        page_size: int = 100,
        max_pages: int | None = None,
    ) -> list[Friend]:
        if not include_online and not include_offline:
            return []
        if page_size <= 0:
            raise VRChatError("page_size は正の整数である必要があります")
        friends: list[Friend] = []
        if include_online:
            friends.extend(
                self._fetch_friends_paginated(
                    offline=False, page_size=page_size, max_pages=max_pages
                )
            )
        if include_offline:
            friends.extend(
                self._fetch_friends_paginated(
                    offline=True, page_size=page_size, max_pages=max_pages
                )
            )
        return friends

    def fetch_mutual_friends(
        self,
        user_id: str,
        *,
        page_size: int = 100,
        max_pages: int | None = None,
    ) -> list[Friend]:
        cleaned_user_id = user_id.strip()
        if not cleaned_user_id:
            raise VRChatError("user_id が空です")
        if page_size <= 0:
            raise VRChatError("page_size は正の整数である必要があります")
        friends: list[Friend] = []
        offset = 0
        completed_pages = 0
        while True:
            response = self._request(
                "GET",
                f"/users/{cleaned_user_id}/mutuals/friends",
                params={
                    "n": str(page_size),
                    "offset": str(offset),
                },
            )
            payload = response.json()
            if not isinstance(payload, list):
                raise VRChatError("想定外のレスポンス形式です")
            batch = [Friend.from_payload(item) for item in payload]
            friends.extend(batch)
            if len(batch) < page_size:
                break
            completed_pages += 1
            if max_pages is not None and max_pages > 0 and completed_pages >= max_pages:
                break
            offset += page_size
        return friends

    def search_friends_by_display_name(
        self,
        display_name: str,
        *,
        page_size: int = 60,
        max_pages: int | None = None,
    ) -> list[Friend]:
        term = display_name.strip()
        if not term:
            raise VRChatError("displayName が空です")
        if page_size <= 0:
            raise VRChatError("page_size は正の整数である必要があります")
        matches: list[Friend] = []
        offset = 0
        completed_pages = 0
        while True:
            response = self._request(
                "GET",
                "/users",
                params={
                    "search": term,
                    "n": str(page_size),
                    "offset": str(offset),
                },
            )
            payload = response.json()
            if not isinstance(payload, list):
                raise VRChatError("想定外のレスポンス形式です")
            for item in payload:
                if not item.get("isFriend"):
                    continue
                friend = Friend.from_payload(item)
                if friend.display_name == term:
                    matches.append(friend)
            if len(payload) < page_size:
                break
            completed_pages += 1
            if max_pages is not None and max_pages > 0 and completed_pages >= max_pages:
                break
            offset += page_size
        return matches

    def _fetch_friends_paginated(
        self,
        *,
        offline: bool,
        page_size: int,
        max_pages: int | None,
    ) -> list[Friend]:
        friends: list[Friend] = []
        offset = 0
        completed_pages = 0
        while True:
            response = self._request(
                "GET",
                "/auth/user/friends",
                params={
                    "offline": str(offline).lower(),
                    "n": str(page_size),
                    "offset": str(offset),
                },
            )
            payload = response.json()
            if not isinstance(payload, list):
                raise VRChatError("想定外のレスポンス形式です")
            batch = [Friend.from_payload(item) for item in payload]
            friends.extend(batch)
            if len(batch) < page_size:
                break
            completed_pages += 1
            if max_pages is not None and max_pages > 0 and completed_pages >= max_pages:
                break
            offset += page_size
        return friends

    def _handle_two_factor(self, methods: Sequence[str]) -> None:
        handled_totp = False
        for method in methods:
            normalized = method.strip()
            if normalized not in {"emailOtp", "totp", "otp"}:
                raise VRChatError(f"未対応の二要素認証方式です: {normalized}")
            typed_method = cast(TwoFactorMethod, normalized)
            if typed_method in {"totp", "otp"}:
                if handled_totp:
                    continue
                handled_totp = True
                endpoint_key = "totp"
            else:
                endpoint_key = "emailOtp"
            instruction = TWO_FACTOR_LABELS[typed_method]
            if self._code_provider is None:
                raise VRChatError("二要素認証コードを入力する手段がありません")
            code = self._code_provider(typed_method, instruction).strip()
            if not code:
                raise VRChatError("空のコードは送信できません")
            endpoint = TWO_FACTOR_ENDPOINTS[endpoint_key]
            response = self._request("POST", endpoint, json={"code": code})
            if response.status_code != httpx.codes.OK:
                raise VRChatError("二要素認証に失敗しました")

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._client.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as exc:
            body = exc.response.text
            snippet = body[:200]
            raise VRChatError(
                f"{exc.request.method} {exc.request.url} -> {exc.response.status_code}: {snippet}"
            ) from exc
        except httpx.HTTPError as exc:  # pragma: no cover - network failures
            raise VRChatError(f"HTTP通信に失敗しました: {exc}") from exc
