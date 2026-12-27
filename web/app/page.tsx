import { FileAnalyzer } from "./file-analyzer";
import { TextAnalyzer } from "./text-analyzer";

export default function Page() {
  return (
    <main>
      <h1>MeCab 形態素解析</h1>
      <TextAnalyzer />
      <FileAnalyzer />
    </main>
  );
}
