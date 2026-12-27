import type { ResultRow, Token } from "./api";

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
        {rows.map(({ row, tokens }) => (
          <tbody key={row}>
            {tokens.length === 0 ? (
              <tr>
                <th scope="rowgroup">{row}</th>
                <td colSpan={5}>（語なし）</td>
              </tr>
            ) : (
              tokens.map((token, index) => (
                <tr key={index}>
                  {index === 0 && (
                    <th scope="rowgroup" rowSpan={tokens.length}>
                      {row}
                    </th>
                  )}
                  <TokenCells token={token} />
                </tr>
              ))
            )}
          </tbody>
        ))}
      </table>
    </div>
  );
}
