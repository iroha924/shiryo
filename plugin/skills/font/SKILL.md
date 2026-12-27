---
name: font
description: Shiryo の資料全体に使う書体を確認、試し書き、設定、標準に戻す。Google Fonts のファミリー名を指定できる。色の選択は theme を使う。
---

# 資料のフォントを選ぶ

このファイルから見た `../../scripts/shiryo.py` の絶対パスを cli とする。Python 3.9 以上を使う。Windows の PowerShell では python3 -B を py -3 -X utf8 -B に置き換える。py がない場合は Python 3.9 以上の python を使う。

1. `python3 -B "$cli" font show` で現在の font と theme を伝える。指定がなければ、今のまま、M PLUS 1p、Zen Maru Gothic、ほかの Google Fonts の書体名から選んでもらう。最初の2書体は同梱。設定が壊れていたら書き換えない。
2. ファミリー名は公式の英語表記で指定する。URL、CSS、任意のフォントファイルは受け取らない。外部書体は Google Fonts 公式リポジトリの OFL 版で標準の TTF があり、日本語を含むものに対応する。取得先へ送るのは書体の指定だけ。社内ネットワークで接続できなければ、理由と同梱候補を案内する。
3. 見本を求められたら未使用の HTML パスを output とし、次を実行する。見本を示してから保存するかを聞く。確認のために開いたタブは閉じる。適用やリセットを既に明示されていれば再確認しない。

```sh
python3 -B "$cli" font preview "Zen Maru Gothic" "$output"
```

4. 既定値変更の依頼がある場合だけ `python3 -B "$cli" font set "Zen Maru Gothic"` の名前を選んだ書体に置き換えて実行する。リセットは "M PLUS 1p" を指定する。font show で結果を読み直す。失敗したら理由を伝え、保存済みと報告しない。
5. 今回だけなら設定を変えず report の font 指定を使う。更新では明示された場合だけ changes.font を指定する。欠けた字があれば場所と文字を伝え、別の書体にするか原稿を直すかを確認する。ほかのフォントで補わない。
