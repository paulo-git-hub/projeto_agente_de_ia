import type { ReactNode } from "react";

interface MarkdownViewProps {
  text: string;
}

function renderInline(line: string, keyPrefix: string): ReactNode[] {
  const tokens = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return <strong key={key}>{token.slice(2, -2)}</strong>;
    }
    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      return (
        <code key={key} className="inline-code">
          {token.slice(1, -1)}
        </code>
      );
    }
    return <span key={key}>{token}</span>;
  });
}

export function MarkdownView({ text }: MarkdownViewProps) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let listBuffer: string[] = [];

  const flushList = (keySuffix: string) => {
    if (listBuffer.length === 0) return;
    const items = listBuffer;
    listBuffer = [];
    blocks.push(
      <ul key={`list-${keySuffix}`} className="md-list">
        {items.map((item, idx) => (
          <li key={`li-${keySuffix}-${idx}`}>
            {renderInline(item, `li-${keySuffix}-${idx}`)}
          </li>
        ))}
      </ul>,
    );
  };

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(`empty-${index}`);
      return;
    }

    if (line.startsWith("- ") || line.startsWith("* ")) {
      listBuffer.push(line.slice(2).trim());
      return;
    }

    flushList(`line-${index}`);

    if (line.startsWith("### ")) {
      blocks.push(
        <h4 key={`h4-${index}`} className="md-h4">
          {renderInline(line.slice(4), `h4-${index}`)}
        </h4>,
      );
      return;
    }

    if (line.startsWith("## ") || line.startsWith("# ")) {
      const content = line.replace(/^#{1,3}\s+/, "");
      blocks.push(
        <h3 key={`h3-${index}`} className="md-h3">
          {renderInline(content, `h3-${index}`)}
        </h3>,
      );
      return;
    }

    blocks.push(
      <p key={`p-${index}`} className="md-p">
        {renderInline(line, `p-${index}`)}
      </p>,
    );
  });

  flushList("end");

  return <div className="markdown-view">{blocks}</div>;
}
