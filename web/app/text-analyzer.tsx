"use client";

import { type FormEvent, useState } from "react";
import { type Token, errorMessage, tokenize } from "./api";
import { TokenTable } from "./token-table";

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
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <h2>テキスト入力</h2>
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
