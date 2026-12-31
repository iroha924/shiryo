# Shiryo

Claude Code と Codex で、手元の原稿や検証結果を PC 向けの HTML 資料にまとめます。作成には Python 3.9 以上を使います。完成した資料はブラウザで開けます。

| スキル | 依頼例 |
| --- | --- |
| report | この CSV から曜日別の問い合わせ件数を比較する資料を作って |
| review | この HTML のグラフと元の集計表を照合して |

既存資料を更新するときは、元の HTML と変更点を渡してください。原本を残して別名で保存します。表示検査と独立レビューが終わるまでは下書きです。表示検査には、PC に入っている Chrome か Edge を画面に出さずに使います。どちらもない場合や、会社の設定で起動できない場合は、アプリのブラウザ機能で確かめます。本文は更新用データにも残るので、共有範囲を確認してください。

Markdown の取り込みには markdown-it-py、Excel には openpyxl、画像を含む資料の作成・更新・検査には Pillow が必要です。書体は同梱の M PLUS 1p（SIL Open Font License）を使います。書体の検査には fonttools 4.60.2 を同梱しています。

資料の見た目は1種類です。色や書体を変えたいときは、完成した HTML を渡して頼むと、元の資料を残して変更した複製を作ります。複製は Shiryo で更新できないので、内容を直すときは元の資料を使ってください。以前の版で Kohaku や別の書体を選んだ資料は、そのまま開けて更新もできます。

## macOS と Windows での導入

Git と Python 3.9 以上を用意します。会社の PC では利用を許可されたアカウントと環境で実行してください。リポジトリは公開しているので、GitHub の閲覧権限は要りません。まず main を読めることを確認します。

```sh
git ls-remote --exit-code https://github.com/iroha924/shiryo.git refs/heads/main
```

SSH を使う場合は URL を `git@github.com:iroha924/shiryo.git` に置き換えます。コミット ID が表示されたら、使うアプリのコマンドを実行します。すでに shiryo が登録されている場合は先に「登録元を変更する」を確認してください。

### Claude Code

```sh
claude plugin marketplace add iroha924/shiryo
claude plugin install shiryo@shiryo
claude plugin list
```

### Codex

```sh
codex plugin marketplace add iroha924/shiryo --ref main
codex plugin add shiryo@shiryo
codex plugin list
```

アプリを再起動し、新しいセッションで Shiryo のスキルが表示されることを確認してください。両方を使う場合は、表示される版が両方とも [plugin.json](plugin.json) の version と一致することを確認します。

## 登録元を変更する

現在の登録先を控え、ローカルの marketplace フォルダは残します。GitHub の読み取りに失敗したら、今の登録を変更しないでください。片方のアプリで導入と動作確認を終えてから、もう片方に進みます。

Claude Code では次を実行し、上の Claude Code の導入手順に進みます。

```sh
claude plugin uninstall shiryo@shiryo
claude plugin marketplace remove shiryo
```

Codex では次を実行し、上の Codex の導入手順に進みます。

```sh
codex plugin remove shiryo@shiryo
codex plugin marketplace remove shiryo
```

途中で失敗したら、残っている登録を確認します。元に戻すには新しく追加した Shiryo の登録だけを同じ手順で外し、導入手順の marketplace add の引数を、控えておいたローカルフォルダの絶対パスに置き換えます。パスは二重引用符で囲み、ローカルの場合は --ref main を外します。再インストールされるのは、そのフォルダにある版です。

## GitHub から更新する

Claude Code では次のコマンドを使います。

```sh
claude plugin marketplace update shiryo
claude plugin update shiryo@shiryo
```

Codex では次のコマンドを使います。

```sh
codex plugin marketplace upgrade shiryo
codex plugin add shiryo@shiryo
```

更新後はアプリを再起動して版を確認します。
