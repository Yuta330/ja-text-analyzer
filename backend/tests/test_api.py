import pytest
from fastapi.testclient import TestClient

from app import main, tokenizer

client = TestClient(main.app, raise_server_exceptions=False)


def post(text):
    return client.post("/v1/tokenize", json={"text": text})


def test_tokenize():
    response = post("猫が走った")
    assert response.status_code == 200
    assert response.json()["tokens"][2:] == [
        {"surface": "走っ", "pos": "動詞", "pos_detail": ["自立"], "base_form": "走る", "reading": "ハシッ"},
        {"surface": "た", "pos": "助動詞", "pos_detail": [], "base_form": "た", "reading": "タ"},
    ]


@pytest.mark.parametrize("text", ["", " \n\u3000"])
def test_blank_input(text):
    response = post(text)
    assert response.status_code == 200
    assert response.json() == {"tokens": []}


def test_unknown_word_returns_null():
    token = post("ホゲラッチョ").json()["tokens"][0]
    assert token["base_form"] is None
    assert token["reading"] is None


def test_size_limit_is_counted_in_utf8_bytes():
    limit = main.MAX_TEXT_BYTES
    assert limit == 102_400
    text = "猫" * (limit // 3) + "a" * (limit % 3)
    assert post(text).status_code == 200
    assert post(text + "a").status_code == 413


@pytest.mark.parametrize("body", [{}, {"text": None}, {"text": 1}, {"text": ["猫"]}, [], "猫", None])
def test_invalid_body(body):
    assert client.post("/v1/tokenize", json=body).status_code == 422


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"{",
        b'{"text": "\\ud800"}',
        b'{"text": NaN}',
        b'{"text": "\xff"}',
        b"[" * 100_000,
        b'{"text": ' + b"9" * 5_000 + b"}",
    ],
)
def test_malformed_body_is_client_error(content):
    response = client.post("/v1/tokenize", content=content, headers={"Content-Type": "application/json"})
    assert response.status_code in (400, 422)


def test_validation_error_does_not_echo_input():
    response = client.post("/v1/tokenize", json={"text": ["ひみつの文章"]})
    assert response.status_code == 422
    assert "ひみつの文章" not in response.text


def test_healthz():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_reports_missing_dictionary(monkeypatch):
    monkeypatch.setattr(tokenizer, "DICDIR", "/nonexistent")
    monkeypatch.setattr(tokenizer, "_local", tokenizer.threading.local())
    assert client.get("/healthz").status_code == 503
