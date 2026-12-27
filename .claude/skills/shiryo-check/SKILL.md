---
name: shiryo-check
description: Shiryo の変更のテスト、旧版照合、配布ファイルとブラウザ表示の検査に使う。個別の資料の内容レビューは shiryo:review を使う。
---

- 開発中は `python -X utf8 scripts/dev.py check` を実行する。失敗やスキップがあれば原因を特定する。
- ワークフローを変更したときは送信前に `actionlint .github/workflows/check.yml` で YAML と Actions の構文を確認する。
- 送信前はステージした全ファイルに対して `python scripts/dev.py inventory` と `git diff --cached --check` を実行する。差分に個人資料や環境設定がないか読む。
- コミット後は `python -X utf8 scripts/dev.py check --committed --browser` を実行する。旧作例が手元に7件ある環境では `--local` も付ける。画面の変更時は実際に見て、確認用ブラウザを閉じる。
- 未実行の環境や失敗した項目は結果と分けて報告する。配布や設定の変更は行わない。
