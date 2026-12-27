"""テキストを渡すとトークンの一覧を返す、形態素解析の本体。

FastAPIにもCeleryにも依存させない。
"""

import os
import re
import threading
from dataclasses import dataclass

import MeCab

DICDIR = os.environ.get("MECAB_DICDIR", "/var/lib/mecab/dic/ipadic-utf8")

# MeCabはNUL以降を読まず、また65,535バイトを超える空白が続くと、その先を黙って捨てる。
# IPADICが空白とみなす文字(空白、タブ、U+00D0)とNULの連なりを、空白1つにまとめて防ぐ。
_BLANKS = re.compile("[\0 \t\u00d0]+")

# Taggerはスレッド間で共有できないため、スレッドごとに1つ持つ。
_local = threading.local()


@dataclass(frozen=True, slots=True)
class Token:
    surface: str
    pos: str
    pos_detail: list[str]
    base_form: str | None
    reading: str | None


def _tagger() -> MeCab.Tagger:
    tagger = getattr(_local, "tagger", None)
    if tagger is None:
        # 出力形式を固定するため、環境のmecabrcは読まない。
        tagger = _local.tagger = MeCab.Tagger(f'-r /dev/null -d "{DICDIR}"')
    return tagger


def _to_token(surface: str, feature: str) -> Token:
    # 品詞, 細分類1〜3, 活用型, 活用形, 原形, 読み, 発音
    # 辞書にない語には、読みと発音の項目がない。
    fields = feature.split(",")

    def value(index: int) -> str | None:
        return fields[index] if index < len(fields) and fields[index] != "*" else None

    return Token(
        surface=surface,
        pos=fields[0],
        pos_detail=[f for f in fields[1:4] if f != "*"],
        base_form=value(6),
        reading=value(7),
    )


def tokenize(text: str) -> list[Token]:
    """テキストを品詞分解する。改行は文の区切りとして扱う。"""
    tagger = _tagger()
    tokens = []
    for line in text.splitlines():
        if not line.strip():
            continue
        node = tagger.parseToNode(_BLANKS.sub(" ", line))
        while node:
            if node.stat not in (MeCab.MECAB_BOS_NODE, MeCab.MECAB_EOS_NODE):
                tokens.append(_to_token(node.surface, node.feature))
            node = node.next
    return tokens
