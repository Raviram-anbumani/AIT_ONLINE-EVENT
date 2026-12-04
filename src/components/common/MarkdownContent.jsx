import { Fragment } from 'react';

function renderInlineTokens(text, dark = false) {
  if (!text) return null;
  // Split inline code (`...`), bold (**...**), italic (*...*), inline math ($...$)
  const tokenRegex = /(`[^`]+`|\*\*[^*]+\*\*|\$[^$]+\$|\*[^*]+\*)/g;
  const parts = String(text).split(tokenRegex);

  return parts.map((part, idx) => {
    if (!part) return null;
    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      return (
        <code
          key={idx}
          className={`rounded px-1.5 py-0.5 font-mono text-[0.9em] ${
            dark ? 'bg-[#151724] text-[#9F8CFF]' : 'bg-[#F0F1FA] text-[#5741C8]'
          }`}
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      return (
        <strong key={idx} className={dark ? 'font-extrabold text-white' : 'font-extrabold text-[#252640]'}>
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('$') && part.endsWith('$') && part.length >= 2) {
      return (
        <span
          key={idx}
          className={`inline-block rounded px-1 font-mono text-[0.92em] italic ${
            dark ? 'bg-[#25283D] text-[#6EE7B7]' : 'bg-[#F6F7FC] text-[#252640]'
          }`}
        >
          {part.slice(1, -1)}
        </span>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length >= 2) {
      return (
        <em key={idx} className="italic">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

/**
 * Renders structured problem descriptions safely without HTML injection:
 * paragraphs, headings (# / ## / ###), bullet & numbered lists,
 * fenced code blocks (```), and inline/display math notation ($...$, $$...$$).
 */
export function MarkdownContent({ content = '', dark = false, className = '' }) {
  if (!content || !String(content).trim()) {
    return null;
  }

  const lines = String(content).replace(/\r\n/g, '\n').split('\n');
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Fenced code block
    if (line.trim().startsWith('```')) {
      const lang = line.trim().slice(3).trim();
      const codeLines = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      blocks.push({ type: 'code', lang, value: codeLines.join('\n') });
      i += 1;
      continue;
    }

    // Display math block $$...$$
    if (line.trim().startsWith('$$')) {
      const mathLines = [];
      if (line.trim().endsWith('$$') && line.trim().length > 4) {
        blocks.push({ type: 'math', value: line.trim().slice(2, -2).trim() });
        i += 1;
        continue;
      }
      i += 1;
      while (i < lines.length && !lines[i].trim().endsWith('$$')) {
        mathLines.push(lines[i]);
        i += 1;
      }
      blocks.push({ type: 'math', value: mathLines.join('\n').trim() });
      i += 1;
      continue;
    }

    // Headings
    const hMatch = /^(#{1,3})\s+(.+)$/.exec(line.trim());
    if (hMatch) {
      blocks.push({ type: 'heading', level: hMatch[1].length, value: hMatch[2] });
      i += 1;
      continue;
    }

    // Bullet list
    if (/^[-*]\s+/.test(line.trim())) {
      const items = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ul', items });
      continue;
    }

    // Numbered list
    if (/^\d+\.\s+/.test(line.trim())) {
      const items = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ol', items });
      continue;
    }

    // Blank line
    if (!line.trim()) {
      i += 1;
      continue;
    }

    // Paragraph lines until blank/block delimiter
    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('```') &&
      !lines[i].trim().startsWith('$$') &&
      !/^#{1,3}\s+/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i]);
      i += 1;
    }
    blocks.push({ type: 'p', value: paraLines.join(' ') });
  }

  const baseText = dark ? 'text-[#E4E7F5]' : 'text-[#525573]';
  const headingText = dark ? 'text-white' : 'text-[#252640]';

  return (
    <div className={`space-y-2.5 text-sm leading-relaxed ${baseText} ${className}`}>
      {blocks.map((block, bIdx) => {
        if (block.type === 'heading') {
          const sizeClass =
            block.level === 1 ? 'text-base' : block.level === 2 ? 'text-sm' : 'text-xs';
          return (
            <h4 key={bIdx} className={`font-extrabold ${sizeClass} ${headingText} pt-1`}>
              {renderInlineTokens(block.value, dark)}
            </h4>
          );
        }
        if (block.type === 'code') {
          return (
            <pre
              key={bIdx}
              className="overflow-x-auto rounded-xl border border-[#2D3048] bg-[#12131D] p-3 font-mono text-xs text-[#E4E7F5]"
            >
              <code>{block.value}</code>
            </pre>
          );
        }
        if (block.type === 'math') {
          return (
            <div
              key={bIdx}
              className={`overflow-x-auto rounded-xl px-3 py-2 text-center font-mono text-xs italic ${
                dark ? 'bg-[#25283D] text-[#6EE7B7]' : 'bg-[#F6F7FC] text-[#252640]'
              }`}
            >
              {block.value}
            </div>
          );
        }
        if (block.type === 'ul') {
          return (
            <ul key={bIdx} className="list-disc space-y-1 pl-5">
              {block.items.map((item, idx) => (
                <li key={idx}>{renderInlineTokens(item, dark)}</li>
              ))}
            </ul>
          );
        }
        if (block.type === 'ol') {
          return (
            <ol key={bIdx} className="list-decimal space-y-1 pl-5">
              {block.items.map((item, idx) => (
                <li key={idx}>{renderInlineTokens(item, dark)}</li>
              ))}
            </ol>
          );
        }
        return <p key={bIdx}>{renderInlineTokens(block.value, dark)}</p>;
      })}
    </div>
  );
}
