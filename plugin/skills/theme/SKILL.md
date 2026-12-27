---
name: theme
description: Shiryo で新しく作る HTML の既定テーマを確認・比較・変更する。標準の Classic と、琥珀色とオリーブのレトロな Kohaku を選べる。Claude Code と Codex で共通。
---

# Shiryo のテーマを選ぶ

このファイルから見た `../../scripts/shiryo.py` を絶対パスで cli、`../../assets/examples/example.json` を sample とする。Python 3.9 以上で実行する。

Windows の PowerShell では python3 -B を py -3 -X utf8 -B に置き換える。py がなければ Python 3.9 以上の python を使う。日本語や空白を含むパスは引用符で囲み、PowerShell の自動変数 $input は $inputFile に読み替える。書き出す JSON は UTF-8 を使う。

1. `python3 -B "$cli" theme show` で現在のテーマを読み、Classic（標準）または Kohaku（琥珀）として伝える。設定がなければ Classic。エラーなら原因を伝えて停止し、設定を削除・上書きしない。
2. 変更先が未指定なら「今のまま」「Classic」「Kohaku」「見本を比較」から選んでもらう。現在値と、次に作る資料に反映されることを示す。ライトとダークは資料の右上でいつでも切り替えられるため、設定では聞かない。
3. 比較を希望したら、新しい作業用ディレクトリを work として、次の2ファイルを生成する。両方のリンクを提示して希望を聞く。確認用に開いたブラウザは自分のタブだけを閉じる。

```sh
python3 -B "$cli" create "$sample" "$work/classic.html" --theme classic
python3 -B "$cli" create "$sample" "$work/kohaku.html" --theme kohaku
```

4. 今のまま、キャンセル、閲覧だけなら書き込まない。既定値の変更を明示されたときだけ、選択に応じて `python3 -B "$cli" theme set kohaku` または `python3 -B "$cli" theme set classic` を実行する。show で読み直してから結果を伝える。保存先は ~/.config/shiryo/settings.json。書き込みが拒否された場合は成功扱いせず、同じコマンドを絶対パスで示す。
5. 今回の資料だけの指定なら設定を変えず report を使う。既存資料のテーマ変更は更新として別名保存する。
