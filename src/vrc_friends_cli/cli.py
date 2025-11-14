from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from dataclasses import asdict
from getpass import getpass

from dotenv import load_dotenv

from .api import DEFAULT_USER_AGENT, TwoFactorMethod, VRChatClient, VRChatError
from .models import Friend

ENV_USERNAME = "VRCHAT_USERNAME"
ENV_PASSWORD = "VRCHAT_PASSWORD"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vrc-friends-cli",
        description="VRChat公式APIから現在のフレンド一覧を安全に取得します",
    )
    parser.add_argument(
        "--username", help="VRChatのユーザー名。未指定時はVRCHAT_USERNAME環境変数を参照"
    )
    parser.add_argument(
        "--password",
        help="VRChatのパスワード。未指定時はVRCHAT_PASSWORD環境変数、または安全なパスワードプロンプトを使用",
    )
    parser.add_argument(
        "--user-agent",
        default=DEFAULT_USER_AGENT,
        help="公式が推奨する連絡先入りのUser-Agent。必ず自分の連絡先に置き換えてください",
    )
    parser.add_argument(
        "--output",
        choices=["table", "json"],
        default="table",
        help="出力フォーマット",
    )
    parser.add_argument(
        "--scope",
        choices=["all", "online", "offline"],
        default="all",
        help="オンライン/オフライン対象を制御",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=100,
        help="1リクエストあたりの取得件数 (1-100 推奨)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="ページ数の上限。0は無制限。大量取得する場合は公式のRate Limitに注意",
    )
    parser.add_argument(
        "--mutual-display-name",
        help="共通フレンドを調べたい相手のdisplayName (完全一致)。重複する場合は全候補を表示",
    )
    parser.add_argument(
        "--include-friends-list",
        action="store_true",
        help="共通フレンド検索と同時に通常のフレンド一覧も取得して表示する",
    )
    return parser


def resolve_credentials(username_arg: str | None, password_arg: str | None) -> tuple[str, str]:
    username = username_arg or os.getenv(ENV_USERNAME)
    password = password_arg or os.getenv(ENV_PASSWORD)

    if not username:
        username = input("VRChatユーザー名を入力してください: ").strip()
    if not username:
        raise SystemExit("ユーザー名が指定されていません")

    if not password:
        try:
            password = getpass("VRChatパスワードを入力してください: ")
        except (EOFError, KeyboardInterrupt) as exc:  # pragma: no cover - 入力キャンセル
            raise SystemExit("パスワード入力がキャンセルされました") from exc
    if not password:
        raise SystemExit("パスワードが指定されていません")

    return username, password


def prompt_two_factor(method: TwoFactorMethod, instruction: str) -> str:
    prompt_label = f"[{method}] {instruction}: "
    return getpass(prompt_label)


def format_friends_text(friends: Sequence[Friend]) -> str:
    if not friends:
        return "フレンドが見つかりませんでした"
    sorted_friends = sorted(friends, key=lambda friend: friend.display_name.casefold())
    lines: list[str] = [f"取得したフレンド: {len(sorted_friends)}人", ""]
    for friend in sorted_friends:
        handle = f"@{friend.username}" if friend.username else ""
        status = friend.status_description or friend.status or "status不明"
        link = friend.bio_links[0] if friend.bio_links else ""
        line = f"- {friend.display_name}"
        if handle:
            line += f" ({handle})"
        line += f" [{status}]"
        if link:
            line += f" <{link}>"
        lines.append(line)
    return "\n".join(lines)


def format_mutual_report(target: Friend, mutual_friends: Sequence[Friend]) -> str:
    header = f"{target.display_name} (ID: {target.id}) との共通フレンド数: {len(mutual_friends)}"
    if not mutual_friends:
        return "\n".join([header, "共通フレンドは見つかりませんでした。"])
    sorted_mutuals = sorted(mutual_friends, key=lambda friend: friend.display_name.casefold())
    lines = [header, ""]
    for friend in sorted_mutuals:
        label = f"- {friend.display_name}"
        if friend.username:
            label += f" (@{friend.username})"
        lines.append(label)
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> None:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.page_size <= 0 or args.page_size > 100:
        parser.error("--page-size は1から100の範囲で指定してください")
    max_pages = args.max_pages if args.max_pages > 0 else None

    include_online = args.scope in {"all", "online"}
    include_offline = args.scope in {"all", "offline"}
    should_fetch_full_list = args.include_friends_list or not args.mutual_display_name

    username, password = resolve_credentials(args.username, args.password)
    mutual_reports: list[str] = []
    missing_mutual_display_name: str | None = None
    friends: list[Friend] = []

    try:
        with VRChatClient(user_agent=args.user_agent, code_provider=prompt_two_factor) as client:
            client.authenticate(username, password)
            if should_fetch_full_list:
                friends = client.fetch_all_friends(
                    include_online=include_online,
                    include_offline=include_offline,
                    page_size=args.page_size,
                    max_pages=max_pages,
                )
            if args.mutual_display_name:
                if should_fetch_full_list:
                    targets = [
                        friend
                        for friend in friends
                        if friend.display_name == args.mutual_display_name.strip()
                    ]
                else:
                    targets = client.search_friends_by_display_name(
                        args.mutual_display_name,
                        page_size=args.page_size,
                        max_pages=max_pages,
                    )
                if not targets:
                    missing_mutual_display_name = args.mutual_display_name
                else:
                    for target in targets:
                        mutuals = client.fetch_mutual_friends(
                            target.id, page_size=args.page_size, max_pages=max_pages
                        )
                        mutual_reports.append(format_mutual_report(target, mutuals))
    except VRChatError as exc:
        raise SystemExit(f"エラー: {exc}") from exc

    if missing_mutual_display_name:
        parser.error(
            f"displayName '{missing_mutual_display_name}' のフレンドはフレンド一覧に存在しません"
        )

    if should_fetch_full_list:
        if args.output == "json":
            payload = [asdict(friend) for friend in friends]
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(format_friends_text(friends))
    elif not mutual_reports:
        print("フレンド一覧取得はスキップされました (--mutual-display-name指定のため)。")

    if mutual_reports:
        print()
        print("\n\n".join(mutual_reports))


if __name__ == "__main__":
    main()
