# Shiryo

手元の原稿や集計データを、ブラウザで開ける1つの HTML 資料にまとめる、Claude Code と Codex 用のプラグインです。

作りたいものを普段の言葉で頼むと、タブ、グラフ、表、図を備えた PC 向けの資料ができます。完成した資料は1つのファイルなので、そのまま渡せます。インターネットにつながっていなくても開けます。

## できること

- **元になるもの**: 文章、CSV、Excel、Markdown、画像
- **資料の種類**: 手順書、議事録、提案書、検証結果、AI の評価レポートなど
- **グラフ**: 棒、折れ線、散布図、ヒートマップ、ヒストグラム、箱ひげ図、ウォーターフォール、サンキー図など
- **図**: フロー図、シーケンス図、システム構成図、AWS・Google Cloud・Azure などのアイコンを使うアーキテクチャ図、ER図、ガントチャート、マインドマップ
- **読む人の操作**: 資料内の検索、表の並べ替えと絞り込み、図の拡大と全画面表示、明るい画面と暗い画面の切り替え、選んだ章だけを順に見せるプレゼン、印刷
- **見た目**: どの資料も同じデザインでそろいます。色や書体は、完成した資料を渡して頼めば変えられます

## 見本

Shiryo 自身を説明する資料を、Shiryo で作りました。しくみの説明のほか、グラフ、表、図の操作も試せます。

**[Shiryo のしくみと使い方](docs/shiryo.html)**（GitHub の画面では開けないので、右上のダウンロードのボタンで保存してから、ブラウザで開いてください）

次の画像は、よく使うものの一部です。データは架空のものです。画像を押すと大きく表示できます。

<table>
<tr>
<td align="center"><img src="docs/images/flow.png" alt="フロー図の見本" width="280"><br>フロー図</td>
<td align="center"><img src="docs/images/sequence.png" alt="シーケンス図の見本" width="280"><br>シーケンス図</td>
<td align="center"><img src="docs/images/architecture.png" alt="アーキテクチャ図の見本" width="280"><br>アーキテクチャ図</td>
</tr>
<tr>
<td align="center"><img src="docs/images/er.png" alt="ER図の見本" width="280"><br>ER図</td>
<td align="center"><img src="docs/images/gantt.png" alt="ガントチャートの見本" width="280"><br>ガントチャート</td>
<td align="center"><img src="docs/images/mindmap.png" alt="マインドマップの見本" width="280"><br>マインドマップ</td>
</tr>
<tr>
<td align="center"><img src="docs/images/line.png" alt="折れ線グラフの見本" width="280"><br>折れ線グラフ</td>
<td align="center"><img src="docs/images/sankey.png" alt="サンキー図の見本" width="280"><br>サンキー図</td>
<td align="center"><img src="docs/images/cases.png" alt="AI の評価結果の見本" width="280"><br>AI の評価結果</td>
</tr>
</table>

## 導入

Python 3.9 以上と Git が必要です。このリポジトリは公開しているので、GitHub の閲覧権限は要りません。

Claude Code の場合:

```sh
claude plugin marketplace add iroha924/shiryo
claude plugin install shiryo@shiryo
```

Codex の場合:

```sh
codex plugin marketplace add iroha924/shiryo --ref main
codex plugin add shiryo@shiryo
```

終わったらアプリを再起動します。Excel、Markdown、画像を使う資料には、Python の追加パッケージも必要です。Chrome か Edge が入っていると、できた資料の表示を7つの画面サイズと印刷で自動的に確かめます。うまく入らないときや登録元を変えるときは、[詳しい導入手順](plugin/README.md)を見てください。

## 使い方

Claude Code か Codex に、元のファイルと作りたいものを伝えます。

**Codex では、作成と更新は「Shiryo の report で」、点検は「Shiryo の review で」と名前を入れて頼んでください。** Codex CLI 0.176.0 以降は、最初に AI へ渡るのがスキルの名前と場所だけなので、名前がないと Shiryo が使われないことがあります。

```text
Shiryo の report で、この CSV から曜日別の問い合わせ件数を比べる資料を作って
Shiryo の review で、この HTML のグラフと元の集計表を照合して
```

Claude Code では、次のように名前を入れなくても頼めます。

| やりたいこと | 頼み方の例 |
| --- | --- |
| 資料を作る | この CSV から、曜日別の問い合わせ件数を比べる資料を作って |
| 構成を図にする | この構成メモを、AWS のアイコンを使ったアーキテクチャ図にして |
| 図を入れる | この移行計画を、ガントチャート付きの資料にして |
| 資料を直す | この HTML の3章に、先週の結果を追加して |
| 内容を確かめる | この HTML のグラフと、元の集計表を照合して |
| 色を変える | 完成したこの HTML を、青を基調にした色に変えて |

資料を直すときは、元のファイルを残して別の名前で保存します。

Codex では、表示の確認でブラウザを起動するときに、承認を求められることがあります。

本文や元データは HTML の中にも残ります。画面に見えない部分も含めて、渡してよい内容か確認してから共有してください。

## 更新

Claude Code の場合:

```sh
claude plugin marketplace update shiryo
claude plugin update shiryo@shiryo
```

Codex の場合:

```sh
codex plugin marketplace upgrade shiryo
codex plugin add shiryo@shiryo
```

更新後はアプリを再起動します。

## 確認した環境と制約

- 作成と表示を確かめたのは、macOS と Chromium（Chrome や Edge の土台になっているブラウザ）です。
- Windows は、以前の版を自動検査で確かめたところまでです。最新の版、表示の自動確認、実際の Windows の PC では未確認です。
- Safari と Firefox での表示、紙への印刷、プロジェクターでのプレゼンは未確認です。
- PC の画面向けです。スマートフォンには対応していません。
- 1つの資料に入れられるのは、表が1つにつき5,000行まで、質問ごとの結果が1,000問まで、画像が20枚までです。

## 開発

進め方は [AGENTS.md](AGENTS.md) にあります。
