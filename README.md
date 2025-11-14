
```bash
uv venv .venv
source .venv/bin/activate
UV_CACHE_DIR=.uv-cache uv pip sync requirements-dev.txt
```

1. `.env`
   ```bash
   export VRCHAT_USERNAME="your-id"
   export VRCHAT_PASSWORD="your-password"
   ```
2. 連絡先入りの User-Agent を指定して実行
   ```bash
   uv run vrc-friends-cli \
     --user-agent "YourApp/1.0 (+discord:example#0000)" \
     --scope all \
     --output table
   ```


| `--scope [all|online|offline]` | 取得対象を切り替え。デフォルトは `all`。 |  
| `--output [table|json]` | ターミナル表示か JSON ダンプを選択。 |  
| `--page-size N` | 1 リクエストあたりの件数（1–100）。 |  
| `--max-pages N` | ページ数の上限。`0` で無制限。 |  
| `--mutual-display-name NAME` | 指定 displayName のフレンドとの共通フレンドを取得し、件数+一覧を表示。完全一致が複数あれば全件を対象。 |  
| `--include-friends-list` | `--mutual-display-name` 利用時でも通常のフレンド一覧を取得・表示する（デフォルトは共通フレンドのみ）。 |  
