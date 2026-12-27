"""登録済みファイルを、メモリに溜めずに1件ずつ読む。"""

import codecs
import csv
import re
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

from app.config import MAX_FILE_BYTES

ENCODINGS = ("utf-8", "cp932")
FORMATS = {".txt": "txt", ".csv": "csv"}

# プレビューと列名の確認で読む範囲。引用符の閉じ忘れや改行のないファイルでも、全体を読まない。
HEAD_BYTES = 256 * 1024

# 既定の131,072文字では長いセルを読めない。ファイル全体が1セルでも読めるようにする。
csv.field_size_limit(MAX_FILE_BYTES)

_LINES = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")


class InputError(Exception):
    """入力ファイルの誤り。メッセージに入力テキストを含めない。"""

    def __init__(self, line: int, reason: str):
        super().__init__(f"{line}行目: {reason}")


def detect_encoding(path: Path) -> str:
    """UTF-8、CP932の順に試す。どちらでも読めなければ、より先まで読めた方を返す。"""
    progress = {}
    for encoding in ENCODINGS:
        decoder = codecs.getincrementaldecoder(encoding)()
        done = 0
        with path.open("rb") as f:
            try:
                while chunk := f.read(1024 * 1024):
                    decoder.decode(chunk)
                    done += len(chunk)
                decoder.decode(b"", final=True)
                return encoding
            except UnicodeDecodeError as e:
                progress[encoding] = done + e.start
    return max(ENCODINGS, key=progress.__getitem__)


def _lines(path: Path, encoding: str) -> Iterator[str]:
    """改行を残したまま1行ずつ返す。改行はLF、CRLF、CRに対応する。"""
    number = 0
    with path.open("rb") as f:
        # CP932の2バイト目に改行のバイトは現れないので、復号の前に行へ分けられる。
        for index, raw in enumerate(f):
            if index == 0 and encoding == "utf-8":
                raw = raw.removeprefix(codecs.BOM_UTF8)
            try:
                text = raw.decode(encoding)
            except UnicodeDecodeError as e:
                line = number + len(_LINES.findall(raw[: e.start].decode(encoding) + "?"))
                raise InputError(line, f"文字コードが{encoding}ではありません") from None
            for line in _LINES.findall(text):
                number += 1
                yield line


def _head_lines(path: Path, encoding: str) -> Iterator[str]:
    """先頭のHEAD_BYTESだけを、読めない文字を置き換えて返す。"""
    with path.open("rb") as f:
        head = f.read(HEAD_BYTES)
        complete = not f.read(1)
    if encoding == "utf-8":
        head = head.removeprefix(codecs.BOM_UTF8)
    # 途中で切った場合、末尾の欠けた文字は文字化けに見えないよう捨てる。
    text = codecs.getincrementaldecoder(encoding)("replace").decode(head, final=complete)
    yield from _LINES.findall(text)


def _csv_records(lines: Iterator[str], *, strict: bool) -> Iterator[list[str]]:
    reader = csv.reader(lines, strict=strict)
    width = None
    while True:
        line = reader.line_num + 1
        try:
            record = next(reader)
        except StopIteration:
            return
        except csv.Error:
            raise InputError(line, "CSVの形式が正しくありません") from None
        if width is None:
            width = len(record)
        elif strict and record and len(record) != width:
            raise InputError(line, "列の数が1行目と違います")
        yield record


def iter_texts(path: Path, encoding: str, column_index: int | None) -> Iterator[str]:
    """解析の単位ごとにテキストを返す。誤りがあればInputErrorを送出する。"""
    if column_index is None:
        for line in _lines(path, encoding):
            yield line.rstrip("\r\n")
        return
    records = _csv_records(_lines(path, encoding), strict=True)
    next(records, None)
    for record in records:
        # 空の行は、空のセルと同じ扱いにする。
        yield record[column_index] if record else ""


def read_columns(path: Path, encoding: str) -> list[str]:
    return next(_csv_records(_head_lines(path, encoding), strict=False), [])


def preview(path: Path, format: str, encoding: str, limit: int = 20) -> tuple[list[str], list[list[str]]]:
    """列名と先頭の行を返す。文字化けを目で確認できるよう、読めない文字は置き換える。"""
    if format == "csv":
        records = _csv_records(_head_lines(path, encoding), strict=False)
        columns = next(records, [])
        return columns, list(islice(records, limit))
    lines = _head_lines(path, encoding)
    return [], [[line.rstrip("\r\n")] for line in islice(lines, limit)]
