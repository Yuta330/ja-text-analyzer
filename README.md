# ja-text-analyzer

日本語のテキストを渡すと、品詞分解した結果を返すサービス。個人の学習・検証用。

現在は段階2で、画面とAPIの両方から短文を解析できる。ファイルの解析は未実装。

認証がないため、手元の環境だけで動かす。個人情報や機密情報は入力しない。

## 起動

Docker Composeが必要。

```sh
cp .env.example .env
docker compose up --build
```

http://localhost:8080 を開くと画面が表示される。curlでは次のように確認する。

```sh
curl http://localhost:8080/healthz
curl http://localhost:8080/v1/tokenize -H 'Content-Type: application/json' -d '{"text": "猫が走った"}'
```

## 停止

起動したターミナルでCtrl+Cを押す。コンテナも消す場合は次を実行する。

```sh
docker compose down
```

## データ削除

現段階では、入力も解析結果も保存しない。コンテナとビルドしたイメージは次で消せる。

```sh
docker compose down --rmi local
```

## テスト

```sh
docker build --target test -t ja-text-analyzer-test backend
docker run --rm ja-text-analyzer-test
```

## 設定

`.env`で変更できる。変更後は`docker compose up -d`で反映する。

| 名前 | 既定値 | 内容 |
|---|---|---|
| `MAX_TEXT_BYTES` | `102400` | `/v1/tokenize`の`text`の上限（UTF-8のバイト数） |
| `PROXY_MAX_BODY_SIZE` | `1MB` | `proxy`が受け付けるリクエスト本文の上限。`MAX_TEXT_BYTES`の6倍より大きくする |

## 解析の扱い

- 改行は文の区切りとして扱い、1行ずつ解析する。
- 連続した空白とNUL文字は、空白1つとして扱う。MeCabがその先のテキストを捨てるのを防ぐため。

## ライセンス表示

- MeCab、mecab-python3: Copyright Taku Kudo, Nippon Telegraph and Telephone Corporation。GPL、LGPL、BSDのうち、BSDライセンスで利用する。
- IPADIC（mecab-ipadic）: Copyright 2000, 2001, 2002, 2003 Nara Institute of Science and Technology。ICOT Free Softwareの条件も適用される。全文はイメージ内の`/usr/share/doc/mecab-ipadic/copyright`にある。
- FastAPI、Pydantic、Next.js、React: MITライセンス。
- Uvicorn: BSD-3-Clauseライセンス。
- Caddy: Apache License 2.0。
