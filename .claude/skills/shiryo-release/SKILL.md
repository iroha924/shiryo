---
name: shiryo-release
description: Shiryo の配布を明示的に依頼されたときに使う。開発の完了や検査だけの依頼から起動しない。
disable-model-invocation: true
---

「出して」などの配布の依頼を承認とみなし、途中で確認を挟まずに最後まで進める。検査の失敗や想定外の差分があれば、push せずに伝える。

1. `git fetch origin main` を実行し、`git log --oneline origin/main..HEAD` で配布する変更を確認する。
2. 機能追加は `python scripts/dev.py release minor --write`、修正だけなら `python scripts/dev.py release patch --write` で版を上げ、コミットする。
3. shiryo-check の配布前の検査を通し、同じ版種別に `--verify` を付けて版と送信先を照合する。
4. `git push origin HEAD:refs/heads/main` を実行する。拒否されたら止め、強制 push はしない。
5. リモートの `main` のコミットと版を確認し、plugin/README.md の更新コマンドを案内する。CI は待たず、使えるときに後から確認する。タグと GitHub Release は作らない。
