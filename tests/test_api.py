from __future__ import annotations

import httpx
import pytest
import respx

from vrc_friends_cli import cli
from vrc_friends_cli.api import BASE_URL, TwoFactorMethod, VRChatClient, VRChatError
from vrc_friends_cli.models import Friend


@respx.mock
def test_fetch_all_friends_without_two_factor(respx_mock: respx.MockRouter) -> None:
    respx_mock.get(f"{BASE_URL}/auth/user").mock(
        return_value=httpx.Response(
            200,
            json={"id": "usr_1", "displayName": "Tester", "requiresTwoFactorAuth": []},
        )
    )
    respx_mock.get(
        f"{BASE_URL}/auth/user/friends",
        params={"offline": "false", "n": "100", "offset": "0"},
    ).mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "fr_1",
                    "displayName": "Online Friend",
                    "username": "friend1",
                    "status": "active",
                    "statusDescription": "in vr",
                    "bioLinks": ["https://twitter.com/example"],
                }
            ],
        )
    )
    respx_mock.get(
        f"{BASE_URL}/auth/user/friends",
        params={"offline": "true", "n": "100", "offset": "0"},
    ).mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "fr_2",
                    "displayName": "Offline Friend",
                    "username": "friend2",
                    "status": "offline",
                    "statusDescription": "sleeping",
                    "bioLinks": [],
                }
            ],
        )
    )

    client = VRChatClient(user_agent="Test/1.0")
    user = client.authenticate("user", "pass")
    assert user.display_name == "Tester"

    friends = client.fetch_all_friends()
    assert len(friends) == 2
    assert {friend.display_name for friend in friends} == {"Online Friend", "Offline Friend"}
    client.close()


@respx.mock
def test_handle_two_factor_totp(respx_mock: respx.MockRouter) -> None:
    auth_route = respx_mock.get(f"{BASE_URL}/auth/user")
    auth_route.side_effect = [
        httpx.Response(
            200,
            json={
                "id": "usr_2",
                "displayName": "Tester",
                "requiresTwoFactorAuth": ["totp"],
            },
        ),
        httpx.Response(
            200,
            json={"id": "usr_2", "displayName": "Tester", "requiresTwoFactorAuth": []},
        ),
    ]

    respx_mock.post(f"{BASE_URL}/auth/twofactorauth/totp/verify").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )

    collected: list[str] = []

    def provider(method: TwoFactorMethod, _: str) -> str:
        collected.append(method)
        return "123456"

    client = VRChatClient(user_agent="Test/1.0", code_provider=provider)
    user = client.authenticate("user", "pass")
    assert user.requires_two_factor == ()
    assert collected == ["totp"]
    client.close()


def test_formatting_output() -> None:
    friends = [
        Friend(
            id="fr_1",
            display_name="Alice",
            username="alice",
            status="active",
            status_description="world hopping",
            bio_links=("https://x.com/alice",),
        ),
        Friend(
            id="fr_2",
            display_name="Bob",
            username=None,
            status=None,
            status_description=None,
            bio_links=(),
        ),
    ]

    output = cli.format_friends_text(friends)
    assert "Alice (@alice)" in output
    assert "Bob" in output
    assert "https://x.com/alice" in output


def test_fetch_all_friends_invalid_page_size() -> None:
    client = VRChatClient(user_agent="Test/1.0")
    with pytest.raises(VRChatError):
        client.fetch_all_friends(page_size=0)
    client.close()


@respx.mock
def test_fetch_mutual_friends(respx_mock: respx.MockRouter) -> None:
    respx_mock.get(
        f"{BASE_URL}/users/usr_target/mutuals/friends",
        params={"n": "100", "offset": "0"},
    ).mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "usr_mutual_1",
                    "displayName": "Mutual A",
                    "username": "mutualA",
                    "status": "online",
                    "statusDescription": "exploring",
                    "bioLinks": [],
                }
            ],
        )
    )
    respx_mock.get(
        f"{BASE_URL}/users/usr_target/mutuals/friends",
        params={"n": "100", "offset": "100"},
    ).mock(return_value=httpx.Response(200, json=[]))

    client = VRChatClient(user_agent="Test/1.0")
    mutuals = client.fetch_mutual_friends("usr_target")
    assert len(mutuals) == 1
    assert mutuals[0].display_name == "Mutual A"
    client.close()


def test_format_mutual_report_includes_count_and_names() -> None:
    target = Friend(
        id="target",
        display_name="Buddy",
        username="buddy",
        status=None,
        status_description=None,
        bio_links=(),
    )
    mutuals = [
        Friend(
            id="mutual",
            display_name="Mutual",
            username="mutual",
            status=None,
            status_description=None,
            bio_links=(),
        )
    ]
    text = cli.format_mutual_report(target, mutuals)
    assert "共通フレンド数: 1" in text
    assert "Mutual" in text


@respx.mock
def test_search_friends_by_display_name_filters_non_friends(
    respx_mock: respx.MockRouter,
) -> None:
    respx_mock.get(
        f"{BASE_URL}/users",
        params={"search": "Target", "n": "60", "offset": "0"},
    ).mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "friend1",
                    "displayName": "Target",
                    "username": "friend1",
                    "isFriend": True,
                },
                {
                    "id": "other",
                    "displayName": "Target",
                    "username": "other",
                    "isFriend": False,
                },
            ],
        )
    )
    respx_mock.get(
        f"{BASE_URL}/users",
        params={"search": "Target", "n": "60", "offset": "60"},
    ).mock(return_value=httpx.Response(200, json=[]))

    client = VRChatClient(user_agent="Test/1.0")
    matches = client.search_friends_by_display_name("Target")
    assert len(matches) == 1
    assert matches[0].id == "friend1"
    client.close()
