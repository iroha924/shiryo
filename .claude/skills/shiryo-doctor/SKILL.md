---
name: shiryo-doctor
description: Shiryo の依存関係や版の不一致、Git と両ホストの開発環境を調べるときに使う。
---

`python scripts/dev.py doctor` を実行する。インストール状態は `claude plugin list` と `codex plugin list --marketplace shiryo` で確認し、キャッシュに残った旧版と区別する。
接続の診断には `git ls-remote --exit-code origin refs/heads/main` を使い、手元の HEAD と照合する。接続できないときは未確認と記録する。
開発用依存が足りない場合は仮想環境で `python -m pip install -r scripts/requirements.txt`、`python -m playwright install chromium` を案内する。診断だけの依頼では再インストール、設定変更、キャッシュ削除を行わない。
