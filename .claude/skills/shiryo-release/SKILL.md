---
name: shiryo-release
description: Shiryo の配布を明示的に依頼されたときに使う。開発の完了や検査だけの依頼から起動しない。
disable-model-invocation: true
---

1. `git status -sb` と `python scripts/dev.py destination` で配布先 iroha924/shiryo だけが登録されていることを確認する。URL の認証情報は出力しない。`git fetch origin main` が失敗したら配布を止める。`git log --oneline origin/main..HEAD` と差分を確認する。配布済みなら再実行しない。
2. 最新の origin/main を含む作業ブランチで、機能追加は `python scripts/dev.py release minor`、修正は `python scripts/dev.py release patch` で次の版を確認する。既に両方の版を更新済みなら再加算しない。未更新なら同じコマンドに `--write` を付け、両 manifest の差分を確認してコミットする。
3. 同じ版種別のコマンドに `--verify` を付け、版と送信先、作業ブランチ、HEAD を照合する。shiryo-check の送信前検査とコミット後の検査を実行する。配布する版、変更、宛先、コミット ID、未検証事項を提示し、承認を確認する。
4. `git push origin HEAD:refs/heads/作業ブランチ名` の末尾に現在の枝名を使って通常 push し、対象 SHA の macOS と Windows の CI がすべて成功したことを確認する。未実行、失敗、タイムアウトでは配布しない。再開時は既存の実行結果と SHA を照合する。
5. PR がある場合は本人の最終レビューを待つ。直接配布を明示承認された場合だけ、直前に origin/main を再取得し、再度 `--verify` を実行し、検査した HEAD が同じで main から早送りできるときに `git push origin HEAD:refs/heads/main` を実行する。拒否時は停止し、履歴を書き換えない。
6. リモート main の SHA、両 manifest の版、main の CI 結果を確認する。失敗時は配布済みかを明示し、旧資料を読める修正版を提案する。成功後は plugin/README.md の更新コマンドを案内する。タグと GitHub Release は作らない。
