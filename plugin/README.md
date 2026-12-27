# Shiryo

Claude Code と Codex で、手元の原稿や検証結果を PC 向けの HTML 資料にまとめます。作成には Python 3.9 以上を使います。完成した資料はブラウザで開けます。

| スキル | 依頼例 |
| --- | --- |
| report | この CSV から曜日別の問い合わせ件数を比較する資料を作って |
| review | この HTML のグラフと元の集計表を照合して |
| theme | Classic と Kohaku を見比べたい |
| font | Zen Maru Gothic の見本を表示して |

既存資料を更新するときは、元の HTML と変更点を渡してください。原本を残して別名で保存します。表示検査と独立レビューが終わるまでは下書きです。本文は更新用データにも残るので、共有範囲を確認してください。

Markdown の取り込みには markdown-it-py、Excel には openpyxl が必要です。同梱の書体は M PLUS 1p と Zen Maru Gothic です。ほかの Google Fonts を取得するときは通信が発生します。
