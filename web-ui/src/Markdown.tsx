// Shows the report. Every part becomes normal React text, so HTML inside a report is never run (SEC-09).
import type { ReactNode } from "react";

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : part,
  );
}
const cells = (row: string) => row.replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());

export default function Markdown({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/).map((block) => block.trim()).filter(Boolean);
  return <article className="report">{blocks.map((block, i) => <Block key={i} lines={block.split("\n")} />)}</article>;
}

function Block({ lines }: { lines: string[] }) {
  const first = lines[0];
  if (first.startsWith("## ")) return <h2>{first.slice(3)}</h2>;
  if (first.startsWith("# ")) return <h1>{first.slice(2)}</h1>;
  if (first.startsWith("> ")) return <blockquote>{inline(lines.map((l) => l.replace(/^> ?/, "")).join(" "))}</blockquote>;
  if (first.startsWith("- ")) {
    return <ul>{lines.map((line, i) => <li key={i}>{inline(line.replace(/^- /, ""))}</li>)}</ul>;
  }
  if (first.startsWith("|")) {
    return (
      <div className="scroll"><table>
        <thead><tr>{cells(first).map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
        <tbody>{lines.slice(2).map((row, r) => <tr key={r}>{cells(row).map((c, i) => <td key={i}>{inline(c)}</td>)}</tr>)}</tbody>
      </table></div>
    );
  }
  return <p>{inline(lines.join(" "))}</p>;
}
