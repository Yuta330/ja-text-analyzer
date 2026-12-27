import type { ResultRow, Token } from "./api";

// 長い行で表が大きくなりすぎ、ブラウザーが固まるのを防ぐ。
const TOKENS_PER_ROW = 100;

function TokenCells({ token }: { token: Token }) {
  return (
    <>
      <td>{token.surface}</td>
      <td>{token.pos}</td>
      <td>{token.pos_detail.join("、")}</td>
      <td>{token.base_form ?? "—"}</td>
      <td>{token.reading ?? "—"}</td>
    </>
  );
}

function TokenHeaders() {
  return (
    <>
      <th scope="col">表層形</th>
      <th scope="col">品詞</th>
      <th scope="col">品詞細分類</th>
      <th scope="col">原形</th>
      <th scope="col">読み</th>
    </>
  );
}

export function TokenTable({ tokens }: { tokens: Token[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <TokenHeaders />
          </tr>
        </thead>
        <tbody>
          {tokens.map((token, index) => (
            <tr key={index}>
              <TokenCells token={token} />
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ResultTable({ rows }: { rows: ResultRow[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">行</th>
            <TokenHeaders />
          </tr>
        </thead>
        {rows.map(({ row, tokens }) => {
          const shown = tokens.slice(0, TOKENS_PER_ROW);
          const hidden = tokens.length - shown.length;
          return (
            <tbody key={row}>
              {tokens.length === 0 && (
                <tr>
                  <th scope="rowgroup">{row}</th>
                  <td colSpan={5}>（語なし）</td>
                </tr>
              )}
              {shown.map((token, index) => (
                <tr key={index}>
                  {index === 0 && (
                    <th scope="rowgroup" rowSpan={shown.length + (hidden > 0 ? 1 : 0)}>
                      {row}
                    </th>
                  )}
                  <TokenCells token={token} />
                </tr>
              ))}
              {hidden > 0 && (
                <tr>
                  <td colSpan={5}>ほか{hidden}語（ダウンロードした結果で確認できます）</td>
                </tr>
              )}
            </tbody>
          );
        })}
      </table>
    </div>
  );
}
