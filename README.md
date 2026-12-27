# ja-text-analyzer

日本語のテキストを渡すと、品詞分解した結果を返すサービス。個人の学習・検証用。

短文はその場で、テキストファイル（`.txt`）とCSV（`.csv`）はジョブとして解析する。画面とAPIのどちらからも使える。

認証がないため、手元の環境だけで動かす。個人情報や機密情報は入力しない。

## 起動

Docker Composeが必要。

```sh
cp .env.example .env
docker compose up --build
```

`.env`のパスワードは仮の値なので、必要に応じて最初の起動の前に変える。DBは最初の起動時の値で作られ、後から`.env`だけを変えても接続できなくなる。

http://localhost:8080 を開くと画面が表示される。curlでは次のように確認する。

```sh
curl http://localhost:8080/healthz
curl http://localhost:8080/v1/tokenize -H 'Content-Type: application/json' -d '{"text": "猫が走った"}'
```

ファイルは、登録、プレビュー、ジョブの作成、状態の確認、結果の取得の順に進める。`{file_id}`と`{job_id}`は、応答の値に置き換える。

```sh
printf 'id,comment\n1,猫が走った\n2,犬も走った\n' > sample.csv
curl http://localhost:8080/v1/files -F file=@sample.csv
curl http://localhost:8080/v1/files/{file_id}/preview
curl http://localhost:8080/v1/jobs -H 'Content-Type: application/json' -d '{"file_id": "{file_id}", "text_column": "comment"}'
curl http://localhost:8080/v1/jobs/{job_id}
curl http://localhost:8080/v1/jobs/{job_id}/result
```

## 停止

起動したターミナルでCtrl+Cを押す。`docker compose up -d`で起動した場合や、コンテナも消す場合は次を実行する。停止しない限り、異常終了したサービスやDockerの再起動後のサービスは自動で起動し直す。

```sh
docker compose down
```

登録したファイル、ジョブの状態、解析結果は残り、次の起動後も使える。

## データ削除

次を実行すると、登録したファイル、ジョブの状態、解析結果がすべて消える。元に戻せない。

```sh
docker compose down --volumes
```

ビルドしたイメージも消す場合は、`--rmi local`を付ける。

## テスト

```sh
docker build --target test -t ja-text-analyzer-test backend
docker run --rm ja-text-analyzer-test
```

このテストは、MySQLの代わりにSQLiteを使い、キューを使わない。

## 設定

`.env`で変更できる。変更後は`docker compose up -d`で反映する。

| 名前 | 既定値 | 内容 |
|---|---|---|
| `MAX_TEXT_BYTES` | `102400` | `/v1/tokenize`の`text`の上限（UTF-8のバイト数） |
| `MAX_FILE_BYTES` | `52428800` | 登録するファイルの上限（バイト数） |
| `PROXY_MAX_BODY_SIZE` | `1MB` | `proxy`が受け付けるリクエスト本文の上限。`MAX_TEXT_BYTES`の6倍より大きくする |
| `PROXY_MAX_FILE_BODY_SIZE` | `53MB` | `/v1/files`用の上限。`MAX_FILE_BYTES`より少し大きくする |
| `WORKER_CONCURRENCY` | `2` | 同時に解析するジョブの数 |
| `WORKER_MEMORY_LIMIT` | `2g` | `worker`全体のメモリ上限 |
| `MYSQL_*` | — | DBの接続情報 |

## 解析の扱い

- 改行は文の区切りとして扱い、1行ずつ解析する。
- 連続した空白とNUL文字は、空白1つとして扱う。MeCabがその先のテキストを捨てるのを防ぐため。
- CSVで、列の数が1行目と違う行があると、ジョブは失敗する。空の行は空のセルとして扱う。
- 同じ名前の列が複数あるときは、最初の列を解析する。画面では2つ目以降を選べない。
- 文字コードの自動判定は、短いファイルでは外れることがある。プレビューで確認し、違っていれば指定する。
- プレビューは、ファイルの先頭256KBまでの範囲で表示する。CSVの列名もこの範囲から読む。
- 1行または1セルが数MBを超えると、メモリが足りずにジョブが失敗することがある。`WORKER_MEMORY_LIMIT`を増やすと解析できる場合がある。

## ライセンス表示

- MeCab、mecab-python3: Copyright Taku Kudo, Nippon Telegraph and Telephone Corporation。GPL、LGPL、BSDのうち、BSDライセンスで利用する。
- IPADIC（mecab-ipadic）: Copyright 2000, 2001, 2002, 2003 Nara Institute of Science and Technology。ICOT Free Softwareの条件も適用される。全文はイメージ内の`/usr/share/doc/mecab-ipadic/copyright`にある。
- FastAPI、Pydantic、SQLAlchemy、Alembic、PyMySQL、Next.js、React: MITライセンス。
- Uvicorn、Celery、Valkey: BSD-3-Clauseライセンス。
- python-multipart、Caddy: Apache License 2.0。
- MySQL Community Server: GPL v2。
