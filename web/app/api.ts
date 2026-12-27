export type Token = {
  surface: string;
  pos: string;
  pos_detail: string[];
  base_form: string | null;
  reading: string | null;
};

export type RegisteredFile = {
  file_id: string;
  filename: string;
  format: "txt" | "csv";
  size_bytes: number;
};

export type Encoding = "utf-8" | "cp932";

export type Preview = {
  encoding: Encoding;
  columns: string[];
  rows: string[][];
};

export type Job = {
  job_id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  done_rows: number;
  total_rows: number | null;
  error: string | null;
};

export type ResultRow = { row: number; tokens: Token[] };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new Error("サーバーに接続できませんでした。");
  }
  if (response.ok) return response;
  if (response.status === 413) {
    throw new ApiError("サイズが上限を超えています。", 413);
  }
  const body = await response.json().catch(() => null);
  throw new ApiError(
    typeof body?.detail === "string"
      ? `${body.detail}。`
      : `処理できませんでした（エラー ${response.status}）。`,
    response.status,
  );
}

function post(path: string, body: object): Promise<Response> {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function tokenize(text: string): Promise<Token[]> {
  const response = await post("/v1/tokenize", { text });
  return (await response.json()).tokens;
}

export async function registerFile(file: File): Promise<RegisteredFile> {
  const body = new FormData();
  body.append("file", file);
  const response = await request("/v1/files", { method: "POST", body });
  return response.json();
}

export async function fetchPreview(fileId: string, encoding?: Encoding): Promise<Preview> {
  const query = encoding ? `?encoding=${encoding}` : "";
  const response = await request(`/v1/files/${fileId}/preview${query}`);
  return response.json();
}

export async function createJob(
  fileId: string,
  encoding: Encoding,
  textColumn: string | null,
): Promise<string> {
  const response = await post("/v1/jobs", {
    file_id: fileId,
    encoding,
    text_column: textColumn,
  });
  return (await response.json()).job_id;
}

export async function fetchJob(jobId: string, signal: AbortSignal): Promise<Job> {
  const response = await request(`/v1/jobs/${jobId}`, { signal });
  return response.json();
}

export function resultUrl(jobId: string): string {
  return `/v1/jobs/${jobId}/result`;
}

// 1行が極端に長い結果を、画面のために読み続けないための上限（文字数）。
const RESULT_HEAD_LENGTH = 4_000_000;

/** 結果の先頭だけを読み、残りは受信せずに打ち切る。長い行があると、limitより少ないことがある。 */
export async function fetchResultHead(
  jobId: string,
  limit: number,
  signal: AbortSignal,
): Promise<ResultRow[]> {
  const response = await request(resultUrl(jobId), { signal });
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  const rows: ResultRow[] = [];
  let rest = "";
  let length = 0;
  while (rows.length < limit && length < RESULT_HEAD_LENGTH) {
    const { done, value } = await reader.read();
    if (done) break;
    length += value.length;
    const lines = (rest + value).split("\n");
    rest = lines.pop()!;
    for (const line of lines.slice(0, limit - rows.length)) {
      rows.push(JSON.parse(line));
    }
  }
  await reader.cancel();
  return rows;
}

export function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : "処理できませんでした。";
}
