
```bash
uv venv .venv
source .venv/bin/activate
UV_CACHE_DIR=.uv-cache uv pip sync requirements-dev.txt
```

`requirements-dev.txt` には本番依存と開発依存がすべて含まれるため、1 回の sync で完了


1. `.env`
   ```bash
   export VRCHAT_USERNAME="your-id"
   export VRCHAT_PASSWORD="your-password"
   ```
2. 必ず連絡先入りの User-Agent を指定して実行
   ```bash
   uv run vrc-friends-cli \
     --user-agent "YourApp/1.0 (+discord:example#0000)" \
     --scope all \
     --output table
   ```

| オプション | 説明 |
| --- | --- |
| `--scope [all|online|offline]` | 取得対象を切り替え。デフォルトは `all`。 |
| `--output [table|json]` | ターミナル表示か JSON ダンプかを選択。 |
| `--page-size N` | 1 リクエストあたりの件数（1–100）。 |
| `--max-pages N` | ページ数の上限。`0` で無制限。フレンド数が多い場合は公式レートに合わせて制限 |
