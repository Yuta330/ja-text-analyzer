export type Token = {
  surface: string;
  pos: string;
  pos_detail: string[];
  base_form: string | null;
  reading: string | null;
};

export function TokenTable({ tokens }: { tokens: Token[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">表層形</th>
            <th scope="col">品詞</th>
            <th scope="col">品詞細分類</th>
            <th scope="col">原形</th>
            <th scope="col">読み</th>
          </tr>
        </thead>
        <tbody>
          {tokens.map((token, index) => (
            <tr key={index}>
              <td>{token.surface}</td>
              <td>{token.pos}</td>
              <td>{token.pos_detail.join("、")}</td>
              <td>{token.base_form ?? "—"}</td>
              <td>{token.reading ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
