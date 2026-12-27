import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import db, files_api, jobs, main, storage, worker
from app.tokenizer import tokenize

client = TestClient(main.app, raise_server_exceptions=False)
pytestmark = pytest.mark.usefixtures("stack")

CSV = "id,comment\n1,猫が走った\n2,犬も走った\n"
BOM = b"\xef\xbb\xbf"


def upload(content, filename="sample.csv"):
    if isinstance(content, str):
        content = content.encode()
    return client.post("/v1/files", files={"file": (filename, content)})


def register(content, filename="sample.csv"):
    response = upload(content, filename)
    assert response.status_code == 201
    return response.json()["file_id"]


def create_job(file_id, **values):
    return client.post("/v1/jobs", json={"file_id": file_id, **values})


def run(content, filename="sample.csv", **values):
    """登録から実行までを行い、ジョブの状態を返す。"""
    if filename.endswith(".csv"):
        values.setdefault("text_column", "comment")
    response = create_job(register(content, filename), **values)
    assert response.status_code == 202
    jobs.run_job(response.json()["job_id"])
    return client.get(response.headers["Location"]).json()


def result(job):
    assert job["status"] == "succeeded", job
    response = client.get(f"/v1/jobs/{job['job_id']}/result")
    assert response.status_code == 200
    rows = [json.loads(line) for line in response.text.split("\n")[:-1]]
    assert [r["row"] for r in rows] == list(range(1, len(rows) + 1))
    assert job["done_rows"] == job["total_rows"] == len(rows)
    return ["|".join(t["surface"] for t in r["tokens"]) for r in rows]


# 登録


def test_register():
    response = upload(CSV, "コメント.CSV")
    assert response.status_code == 201
    body = response.json()
    assert body.pop("file_id")
    assert body == {"filename": "コメント.CSV", "format": "csv", "size_bytes": len(CSV.encode())}


def test_filename_is_not_used_as_path(tmp_path):
    file_id = register("猫", "../../evil.txt")
    assert [p.name for p in (tmp_path / "uploads").iterdir()] == [file_id]


@pytest.mark.parametrize("filename", ["a.xlsx", "a.csv.gz", "a", ".csv"])
def test_unsupported_format(filename):
    assert upload("猫", filename).status_code == 415


def test_empty_file():
    assert upload(b"").status_code == 422


def test_file_size_limit(monkeypatch, tmp_path):
    monkeypatch.setattr(files_api, "MAX_FILE_BYTES", 10)
    assert upload(b"a" * 10, "a.txt").status_code == 201
    assert upload(b"a" * 11, "a.txt").status_code == 413
    assert len(list((tmp_path / "uploads").iterdir())) == 1


def test_long_filename():
    assert upload("猫", "あ" * 251 + ".txt").status_code == 201
    assert upload("猫", "あ" * 252 + ".txt").status_code == 422


def test_multiple_or_missing_files():
    assert client.post("/v1/files", files=[("file", ("a.txt", b"a")), ("file", ("b.txt", b"b"))]).status_code == 422
    assert client.post("/v1/files", files={"other": ("a.txt", b"a")}).status_code == 422
    assert client.post("/v1/files", data={"file": "猫"}).status_code == 422


# プレビュー


def preview(file_id, **params):
    response = client.get(f"/v1/files/{file_id}/preview", params=params)
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize(
    ("content", "encoding"),
    [(CSV.encode(), "utf-8"), (BOM + CSV.encode(), "utf-8"), (CSV.encode("cp932"), "cp932")],
)
def test_preview_csv(content, encoding):
    assert preview(register(content)) == {
        "encoding": encoding,
        "columns": ["id", "comment"],
        "rows": [["1", "猫が走った"], ["2", "犬も走った"]],
    }


def test_preview_text():
    body = preview(register("猫\r\n\r\n" * 15, "a.txt"))
    assert body["columns"] == []
    assert body["rows"] == [["猫"], [""]] * 10


def test_preview_encoding_override_shows_garbled_text():
    file_id = register(CSV)
    body = preview(file_id, encoding="cp932")
    assert body["encoding"] == "cp932"
    assert body["rows"][0][1] != "猫が走った"
    assert client.get(f"/v1/files/{file_id}/preview?encoding=euc-jp").status_code == 422


def test_preview_of_undecodable_file():
    assert preview(register(b"\xff\xff\xff\x81", "a.txt"))["rows"]


@pytest.mark.parametrize(
    ("content", "filename"),
    [('id,comment\n1,"' + "あ\n" * 200_000, "a.csv"), ("あ" * 300_000, "a.txt"), ("い" + "\n" * 300_000, "b.txt")],
)
def test_preview_reads_only_head(content, filename):
    file_id = register(content, filename)
    response = client.get(f"/v1/files/{file_id}/preview")
    assert len(response.content) < 600_000
    assert response.json()["rows"]
    assert "\ufffd" not in response.text


# ジョブ


@pytest.mark.parametrize("content", [CSV.encode(), BOM + CSV.encode(), CSV.encode("cp932")])
def test_csv_job(content, stack):
    job = run(content)
    assert result(job) == ["猫|が|走っ|た", "犬|も|走っ|た"]
    assert stack == [job["job_id"]]


@pytest.mark.parametrize("content", ["猫\n犬\n".encode(), BOM + "猫\r\n犬".encode(), "猫\r犬\r".encode("cp932")])
def test_text_job(content):
    assert result(run(content, "a.txt")) == ["猫", "犬"]


def test_result_uses_same_tokens_as_tokenize():
    job = run("猫が走った", "a.txt")
    line = json.loads(client.get(f"/v1/jobs/{job['job_id']}/result").text)
    expected = client.post("/v1/tokenize", json={"text": "猫が走った"}).json()
    assert line == {"row": 1, **expected}


def test_csv_with_newline_comma_and_quote_in_cell():
    assert result(run('id,comment\n1,"猫\n犬,""鳥"""\n2,魚\n')) == ["猫|犬|,\"|鳥|\"", "魚"]


def test_empty_rows_and_cells_are_kept():
    assert result(run("id,comment\n1,\n\n3,猫\n")) == ["", "", "猫"]
    assert result(run("猫\n\n \n犬\n", "a.txt")) == ["猫", "", "", "犬"]


def test_header_only_csv():
    assert result(run("id,comment\n")) == []


def test_long_cell():
    assert result(run("comment\n" + "猫。" * 100_000 + "\n"))[0].count("猫") == 100_000


def test_same_file_with_different_columns():
    file_id = register("a,b\n猫,犬\n")
    for column, expected in [("a", "猫"), ("b", "犬")]:
        job_id = create_job(file_id, text_column=column).json()["job_id"]
        jobs.run_job(job_id)
        assert result(client.get(f"/v1/jobs/{job_id}").json()) == [expected]


@pytest.mark.parametrize("values", [{}, {"text_column": "ない列"}, {"text_column": "\ud800"}, {"text_column": 1}])
def test_invalid_column(values, stack):
    content = json.dumps({"file_id": register(CSV), **values})
    response = client.post("/v1/jobs", content=content, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert stack == []


def test_invalid_encoding():
    assert create_job(register(CSV), text_column="comment", encoding="euc-jp").status_code == 422


@pytest.mark.parametrize(
    ("content", "filename", "line"),
    [
        ("猫\nひみつ".encode() + b"\xff\n", "a.txt", 2),
        ("猫\rひみつ\r".encode() + b"\xff\r", "a.txt", 3),
        (CSV.encode() + "3,ひみつ".encode() + b"\xff\n", "a.csv", 4),
        ('id,comment\n1,"猫\n犬"\n2,"ひみつ\n', "a.csv", 4),
        ('id,comment\n1,"ひみつ"x\n', "a.csv", 2),
        ("id,comment\n1,ひみつ,3\n", "a.csv", 2),
        ("id,comment\n1\n", "a.csv", 2),
    ],
)
def test_input_error_fails_job(content, filename, line, tmp_path):
    job = run(content, filename, encoding="utf-8")
    assert job["status"] == "failed"
    assert job["error"].startswith(f"{line}行目: ")
    assert "ひみつ" not in job["error"]
    assert client.get(f"/v1/jobs/{job['job_id']}/result").status_code == 409
    assert not list(tmp_path.glob("results/*"))


def test_wrong_encoding_fails_job():
    job = run("猫\n".encode("cp932"), "a.txt", encoding="utf-8")
    assert job["status"] == "failed"


def test_queued_job():
    job_id = create_job(register("猫", "a.txt")).json()["job_id"]
    assert client.get(f"/v1/jobs/{job_id}").json() == {
        "job_id": job_id,
        "status": "queued",
        "done_rows": 0,
        "total_rows": None,
        "error": None,
    }
    assert client.get(f"/v1/jobs/{job_id}/result").status_code == 409


@pytest.mark.parametrize("id", ["0" * 32, "x", "猫", "%FF", "%00"])
def test_unknown_ids(id):
    assert client.get(f"/v1/files/{id}/preview").status_code == 404
    assert client.get(f"/v1/jobs/{id}").status_code == 404
    assert client.get(f"/v1/jobs/{id}/result").status_code == 404
    assert create_job(id).status_code == 404


def test_queue_failure(monkeypatch):
    def fail(_):
        raise ConnectionError

    monkeypatch.setattr(worker, "enqueue", fail)
    assert create_job(register("猫", "a.txt")).status_code == 503
    with db.Session() as session:
        assert session.query(db.Job).one().status == "failed"


# 再実行


def test_finished_job_is_not_run_again():
    job = run("猫", "a.txt")
    path = storage.result_path(job["job_id"])
    before = path.stat().st_mtime_ns
    jobs.run_job(job["job_id"])
    assert path.stat().st_mtime_ns == before


def test_duplicate_run_waits_for_running_job(monkeypatch, tmp_path):
    job_id = create_job(register("猫\n犬", "a.txt")).json()["job_id"]

    def tokenize_with_duplicate(text):
        with pytest.raises(jobs.JobBusy):
            jobs.run_job(job_id)
        return tokenize(text)

    monkeypatch.setattr(jobs, "tokenize", tokenize_with_duplicate)
    jobs.run_job(job_id)
    assert result(client.get(f"/v1/jobs/{job_id}").json()) == ["猫", "犬"]
    assert len(list(tmp_path.glob("results/*"))) == 1


class Killed(BaseException):
    pass


def interrupt(job_id, monkeypatch):
    def killed(_):
        raise Killed

    with monkeypatch.context() as m:
        m.setattr(jobs, "tokenize", killed)
        with pytest.raises(Killed):
            jobs.run_job(job_id)


def test_job_survives_any_number_of_restarts(monkeypatch, tmp_path):
    job_id = create_job(register("猫", "a.txt")).json()["job_id"]
    for _ in range(jobs.MAX_CRASHES + 2):
        interrupt(job_id, monkeypatch)
        assert jobs.unfinished_job_ids() == [job_id]
    jobs.run_job(job_id)
    assert result(client.get(f"/v1/jobs/{job_id}").json()) == ["猫"]
    assert len(list(tmp_path.glob("results/*"))) == 1


def test_job_that_keeps_crashing_worker_fails(monkeypatch, tmp_path):
    job_id = create_job(register("猫", "a.txt")).json()["job_id"]
    for _ in range(jobs.MAX_CRASHES):
        interrupt(job_id, monkeypatch)
        jobs.record_crash(job_id)
    jobs.run_job(job_id)
    assert client.get(f"/v1/jobs/{job_id}").json()["status"] == "failed"
    assert jobs.unfinished_job_ids() == []
    assert not list(tmp_path.glob("results/*"))


def test_database_error_is_left_to_retry(monkeypatch):
    def fail(_):
        raise OperationalError("", {}, Exception())

    job_id = create_job(register("猫", "a.txt")).json()["job_id"]
    with monkeypatch.context() as m:
        m.setattr(jobs, "tokenize", fail)
        with pytest.raises(OperationalError):
            jobs.run_job(job_id)
    jobs.run_job(job_id)
    assert result(client.get(f"/v1/jobs/{job_id}").json()) == ["猫"]


def test_unexpected_error_fails_job_without_input(monkeypatch):
    def fail(text):
        raise RuntimeError(text)

    monkeypatch.setattr(jobs, "tokenize", fail)
    job = run("ひみつ", "a.txt")
    assert job["status"] == "failed"
    assert "ひみつ" not in job["error"]
