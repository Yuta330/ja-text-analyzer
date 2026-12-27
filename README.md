# ja-text-analyzer

日本語のテキストを渡すと、品詞分解した結果を返すサービス。個人の学習・検証用。

現在は段階1で、`api`の`POST /v1/tokenize`と`GET /healthz`だけが動く。

認証がないため、手元の環境だけで動かす。個人情報や機密情報は入力しない。

## 起動

```sh
docker build -t ja-text-analyzer backend
docker run --rm --name ja-text-analyzer -p 127.0.0.1:8000:8000 ja-text-analyzer
```

別のターミナルから確認する。

```sh
curl http://localhost:8000/healthz
curl http://localhost:8000/v1/tokenize -H 'Content-Type: application/json' -d '{"text": "猫が走った"}'
```

## 停止

起動したターミナルでCtrl+Cを押すか、次を実行する。

```sh
docker stop ja-text-analyzer
```

## データ削除

段階1ではデータを保存しない。イメージは`docker rmi ja-text-analyzer`で消せる。

## テスト

```sh
docker build --target test -t ja-text-analyzer-test backend
docker run --rm ja-text-analyzer-test
```

## 設定

環境変数で変更できる。

| 名前 | 既定値 | 内容 |
|---|---|---|
| `MAX_TEXT_BYTES` | `102400` | `/v1/tokenize`の`text`の上限（UTF-8のバイト数） |
| `MECAB_DICDIR` | `/var/lib/mecab/dic/ipadic-utf8` | 辞書の場所 |

## 解析の扱い

- 改行は文の区切りとして扱い、1行ずつ解析する。
- 連続した空白とNUL文字は、空白1つとして扱う。MeCabがその先のテキストを捨てるのを防ぐため。

## ライセンス表示

- MeCab、mecab-python3: Copyright Taku Kudo, Nippon Telegraph and Telephone Corporation。GPL、LGPL、BSDのうち、BSDライセンスで利用する。
- IPADIC（mecab-ipadic）: Copyright 2000, 2001, 2002, 2003 Nara Institute of Science and Technology。ICOT Free Softwareの条件も適用される。全文はイメージ内の`/usr/share/doc/mecab-ipadic/copyright`にある。
- FastAPI、Pydantic: MITライセンス。Uvicorn: BSD-3-Clauseライセンス。
