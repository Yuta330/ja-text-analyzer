"use client";

import { type FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  type Encoding,
  type Job,
  type Preview,
  type RegisteredFile,
  type ResultRow,
  createJob,
  errorMessage,
  fetchJob,
  fetchPreview,
  fetchResultHead,
  registerFile,
  resultUrl,
} from "./api";
import { ResultTable } from "./token-table";

const POLL_INTERVAL_MS = 1500;
const RESULT_ROWS = 100;
const PREVIEW_CELL_LENGTH = 200;
const PREVIEW_COLUMNS = 50;

function shorten(text: string): string {
  return text.length > PREVIEW_CELL_LENGTH ? `${text.slice(0, PREVIEW_CELL_LENGTH)}…` : text;
}

function PreviewTable({ preview }: { preview: Preview }) {
  return (
    <div className="scroll preview">
      <table>
        {preview.columns.length > 0 && (
          <thead>
            <tr>
              {preview.columns.slice(0, PREVIEW_COLUMNS).map((column, index) => (
                <th key={index} scope="col">
                  {shorten(column)}
                </th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {preview.rows.map((row, index) => (
            <tr key={index}>
              {row.slice(0, PREVIEW_COLUMNS).map((cell, cellIndex) => (
                <td key={cellIndex}>{shorten(cell)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function JobProgress({ jobId, onFinish }: { jobId: string; onFinish: () => void }) {
  const [job, setJob] = useState<Job | null>(null);
  const [rows, setRows] = useState<ResultRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;

    async function poll() {
      let next: Job;
      try {
        next = await fetchJob(jobId, controller.signal);
      } catch (e) {
        if (controller.signal.aborted) return;
        // ジョブがないなど、待っても直らない誤りでは再試行しない。
        if (e instanceof ApiError && e.status < 500) {
          setJob(null);
          setError(errorMessage(e));
          onFinish();
          return;
        }
        setError(`${errorMessage(e)}再試行しています。`);
        timer = window.setTimeout(poll, POLL_INTERVAL_MS);
        return;
      }
      setJob(next);
      setError(null);
      if (next.status === "queued" || next.status === "running") {
        timer = window.setTimeout(poll, POLL_INTERVAL_MS);
        return;
      }
      onFinish();
      if (next.status === "succeeded") {
        try {
          setRows(await fetchResultHead(jobId, RESULT_ROWS, controller.signal));
        } catch (e) {
          if (!controller.signal.aborted) {
            setError(`結果を表示できませんでした。${errorMessage(e)}`);
          }
        }
      }
    }

    poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [jobId, onFinish]);

  return (
    <>
      {job?.status === "queued" && <p role="status">順番を待っています…</p>}
      {job?.status === "running" && (
        <p role="status">
          {job.total_rows === null ? "行数を数えています…" : `解析中… ${job.done_rows} / ${job.total_rows}行`}
          <progress aria-label="進捗" max={job.total_rows ?? undefined} value={job.total_rows ? job.done_rows : undefined} />
        </p>
      )}
      {job?.status === "failed" && <p role="alert">解析に失敗しました。{job.error}</p>}
      {error && <p role="alert">{error}</p>}
      {job?.status === "succeeded" && (
        <>
          <p role="status">
            {job.total_rows}行を解析しました。
            {rows && rows.length > 0 && job.total_rows! > rows.length && `先頭の${rows.length}行を表示しています。`}
            {rows?.length === 0 && job.total_rows! > 0 && "1行が長いため、画面には表示できません。ダウンロードして確認してください。"}
          </p>
          <p>
            <a href={resultUrl(jobId)} download>
              結果をダウンロード（JSONL）
            </a>
          </p>
          {rows && rows.length > 0 && <ResultTable rows={rows} />}
        </>
      )}
    </>
  );
}

export function FileAnalyzer() {
  const [selected, setSelected] = useState<File | null>(null);
  const [file, setFile] = useState<RegisteredFile | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [column, setColumn] = useState("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const finish = useCallback(() => setRunning(false), []);

  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  function register(event: FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setFile(null);
    setPreview(null);
    setJobId(null);
    setRunning(false);
    perform(async () => {
      const registered = await registerFile(selected);
      setPreview(await fetchPreview(registered.file_id));
      setFile(registered);
      setColumn("");
    });
  }

  function changeEncoding(encoding: Encoding) {
    perform(async () => {
      setPreview(await fetchPreview(file!.file_id, encoding));
      setColumn("");
    });
  }

  function run(event: FormEvent) {
    event.preventDefault();
    setJobId(null);
    perform(async () => {
      const textColumn = file!.format === "csv" ? preview!.columns[Number(column)] : null;
      setJobId(await createJob(file!.file_id, preview!.encoding, textColumn));
      setRunning(true);
    });
  }

  const firstColumns = new Map<string, number>();
  preview?.columns.forEach((name, index) => {
    if (!firstColumns.has(name)) firstColumns.set(name, index);
  });

  return (
    <section>
      <h2>ファイル</h2>
      <form onSubmit={register}>
        <label htmlFor="file">解析するファイル（.txt、.csv）</label>
        <input
          id="file"
          type="file"
          accept=".txt,.csv"
          required
          onChange={(event) => setSelected(event.target.files?.[0] ?? null)}
        />
        <button type="submit" disabled={busy || running}>
          登録する
        </button>
      </form>

      {file && preview && (
        <form onSubmit={run}>
          <h3>プレビュー: {file.filename}</h3>
          <PreviewTable preview={preview} />
          <label htmlFor="encoding">文字コード（文字化けしていたら変更）</label>
          <select
            id="encoding"
            value={preview.encoding}
            disabled={busy || running}
            onChange={(event) => changeEncoding(event.target.value as Encoding)}
          >
            <option value="utf-8">UTF-8</option>
            <option value="cp932">CP932（Shift_JIS）</option>
          </select>
          {file.format === "csv" && (
            <>
              <label htmlFor="column">解析する列</label>
              <select
                id="column"
                required
                value={column}
                disabled={busy || running}
                onChange={(event) => setColumn(event.target.value)}
              >
                <option value="">選んでください</option>
                {preview.columns.map((name, index) => {
                  // APIは列を名前で受け取るので、同じ名前の2列目以降は選べない。
                  const duplicated = firstColumns.get(name) !== index;
                  return (
                    <option key={index} value={index} disabled={duplicated}>
                      {shorten(name) || "（名前なし）"}
                      {duplicated && "（同じ名前の列があるため選べません）"}
                    </option>
                  );
                })}
              </select>
            </>
          )}
          <button type="submit" disabled={busy || running}>
            解析する
          </button>
        </form>
      )}

      {error && <p role="alert">{error}</p>}
      {jobId && <JobProgress key={jobId} jobId={jobId} onFinish={finish} />}
    </section>
  );
}
