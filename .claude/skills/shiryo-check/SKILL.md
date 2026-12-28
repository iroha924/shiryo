---
name: shiryo-check
description: Shiryo の変更のテスト、旧版照合、配布ファイルとブラウザ表示の検査に使う。個別の資料の内容レビューは shiryo:review を使う。
---

- 開発中は `python -X utf8 scripts/dev.py check` を実行する。画面を変えたら `--browser` も付ける。
- 配布前はコミットしてから `python -X utf8 scripts/dev.py check --committed --browser` を実行する。旧作例が手元に7件ある環境では `--local` も付ける。全部で2分ほどかかる。
- スキル、レビュー担当、モデルを変えたら `python scripts/dev.py eval` で、AI が手順どおりに動くかを確かめる。Claude Code の利用量を使うので、検査には含めない。`python scripts/dev.py eval "pick-*"` のように対象を絞れる。調べるときは `--output` に新しいフォルダーを指定する。
- 新しいファイルを加えたら `python scripts/dev.py inventory` を実行し、私物や秘密情報が入っていないか確かめる。
- ワークフローを変更したら `actionlint .github/workflows/check.yml` を実行する。
- 失敗した項目と実行していない項目は、結果と分けて伝える。
