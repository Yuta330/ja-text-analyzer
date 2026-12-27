from concurrent.futures import ThreadPoolExecutor

import pytest

from app.tokenizer import Token, tokenize


def surfaces(text):
    return [t.surface for t in tokenize(text)]


def test_normal_sentence():
    assert tokenize("猫が走った") == [
        Token("猫", "名詞", ["一般"], "猫", "ネコ"),
        Token("が", "助詞", ["格助詞", "一般"], "が", "ガ"),
        Token("走っ", "動詞", ["自立"], "走る", "ハシッ"),
        Token("た", "助動詞", [], "た", "タ"),
    ]


@pytest.mark.parametrize("text", ["", " ", "\n", " \t\r\n\u3000\n", "\0"])
def test_blank_input(text):
    assert tokenize(text) == []


def test_unknown_word_has_no_base_form_or_reading():
    assert tokenize("ホゲラッチョ") == [Token("ホゲラッチョ", "名詞", ["固有名詞", "組織"], None, None)]


def test_emoji():
    assert surfaces("猫😀") == ["猫", "😀"]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_newline_separates_sentences(newline):
    assert tokenize(f"猫{newline}犬") == tokenize("猫") + tokenize("犬")


@pytest.mark.parametrize("blank", ["\0", " " * 70_000, "\t" * 70_000, "\u00d0" * 40_000])
def test_text_after_blank_is_not_lost(blank):
    assert surfaces(f"猫{blank}犬") == ["猫", "犬"]


def test_concurrent_calls():
    texts = ["猫が走った", "犬も歩けば棒に当たる", "ホゲラッチョを食べた😀"] * 200
    expected = [tokenize(t) for t in texts]
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(tokenize, texts)) == expected
