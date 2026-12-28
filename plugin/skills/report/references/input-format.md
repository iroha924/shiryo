# 基本項目と評価データ

```json
{"version":1,"id":"trial","title":"検索方式の検証","summary":{"title":"検証の結論","text":"条件と根拠"}}
```

- 必須は version、id、title、summary（title と text）。id と discussion 内の各キーは英小文字から始まる英小文字、数字、ハイフン、下線の64字以内。任意の date は YYYY-MM-DD、subtitle は比較条件、source は出典。summary.items は [項目名, 説明] の配列。note は処理図または要約の補足。
- evaluation は methods に2方式、rows に [分野, 共通の母数, 方式1の正答数, 方式2の正答数] を1〜12行。これで横棒・縦棒・円・積み上げ・表を作る。正答数以外の指標を正答数に読み替えない。heat は各セルの母数 size が同じ場合に使い、values に方式2の分野順の正答数を入れる。scatter は軸名 x, y に単位を含め、points は [x値,y値] の配列、caption に観察結果を書く。
- evaluation.conditions は、methods と同じ順の2件の配列で、その評価をどの条件で行ったかを書く。要約に折りたたんで表示し、項目ごとに同じか違うかを示す。原稿に条件があれば必ず入れる。1件の形は次のとおり。
  - 必須: at（実行日時。YYYY-MM-DD または YYYY-MM-DDTHH:MM。末尾に +09:00 などの時差を付けられる）、model（モデル名）。どちらかが原稿になければ conditions を入れず、依頼者に確認する。
  - 任意: prompt（プロンプトの版）、temperature（0〜100の数値）、dataset、method（評価方法）、commit（7〜64桁の16進数）、environment（実行環境）。文字列は200字以内。原稿にない項目は書かない。画面には「未記録」と出るので、推定した値や「不明」を入れない。
  - 資料は共有されるので、environment などに接続先、アカウント名、鍵を書かない。
- summary の本文・見出し・リスト、note、discussion には {{total}}、{{before}}、{{after}}、{{errors}}、{{baseline}}、{{rate}}、{{gain}} を使える。順に母数、前後の正答数、変更後の誤答数、前後の正答率、差のポイント数。率と差は単位込み。増減の向きは更新時にも確認する。
- discussion は固定IDをキーとし、各値に heading、text、note のどれか一つを置く。表示順は記載順。冒頭の見出し、観察結果、解釈、限界を分ける。
