"use client";

import { type FormEvent, useState } from "react";
import { type Token, TokenTable } from "./token-table";

async function tokenize(text: string): Promise<Token[]> {
  let response: Response;
  try {
    response = await fetch("/v1/tokenize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
  } catch {
    throw new Error("サーバーに接続できませんでした。");
  }
  if (response.status === 413) {
    throw new Error("テキストが長すぎます。短くしてからもう一度試してください。");
  }
  if (!response.ok) {
    throw new Error(`解析できませんでした（エラー ${response.status}）。`);
  }
  return (await response.json()).tokens;
}

export function TextAnalyzer() {
  const [text, setText] = useState("");
  const [tokens, setTokens] = useState<Token[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setTokens(null);
    try {
      setTokens(await tokenize(text));
    } catch (e) {
      setError(e instanceof Error ? e.message : "解析できませんでした。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <form onSubmit={handleSubmit}>
        <label htmlFor="text">解析するテキスト</label>
        <textarea
          id="text"
          rows={6}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <button type="submit" disabled={loading}>
          {loading ? "解析中…" : "解析する"}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {tokens?.length === 0 && <p role="status">解析できる語がありません。</p>}
      {tokens && tokens.length > 0 && (
        <>
          <p role="status">{tokens.length}語</p>
          <TokenTable tokens={tokens} />
        </>
      )}
    </section>
  );
}
