import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

const remarkPlugins = [remarkGfm, remarkMath];
const rehypePlugins = [rehypeKatex];

/**
 * A formula written as $$...$$ on a line of its own is meant as a display formula.
 * remark-math only treats it as one when the $$ stand on separate lines.
 */
function normalizeMath(markdown: string): string {
  return markdown.replace(/^[ \t]*\$\$(.+?)\$\$[ \t]*$/gm, (_, formula: string) => `$$\n${formula.trim()}\n$$`);
}

/** Markdown with LaTeX formulas ($...$ inline, $$...$$ as block). */
export function Markdown({ children, className }: { children: string; className?: string }) {
  return (
    <div className={className ?? "markdown"}>
      <ReactMarkdown remarkPlugins={remarkPlugins} rehypePlugins={rehypePlugins}>
        {normalizeMath(children)}
      </ReactMarkdown>
    </div>
  );
}

/** Inline variant for answer options and card faces: no paragraph margins. */
export function InlineMarkdown({ children }: { children: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={remarkPlugins}
      rehypePlugins={rehypePlugins}
      components={{ p: ({ children: inner }) => <span>{inner}</span> }}
    >
      {children}
    </ReactMarkdown>
  );
}

/**
 * Split Markdown into top-level blocks (paragraphs, headings, lists, formula blocks)
 * so that each block can carry its own index. A $$ block or a fenced code block
 * stays together even when it contains blank lines.
 */
export function splitBlocks(markdown: string): string[] {
  const blocks: string[] = [];
  let current: string[] = [];
  let fence: string | null = null;
  const flush = () => {
    const text = current.join("\n").trim();
    if (text) blocks.push(text);
    current = [];
  };
  for (const line of markdown.split("\n")) {
    const trimmed = line.trim();
    if (fence) {
      current.push(line);
      if (fence === "```" ? trimmed.startsWith("```") : trimmed.includes("$$")) fence = null;
      continue;
    }
    if (trimmed.startsWith("```")) {
      fence = "```";
      current.push(line);
      continue;
    }
    // An opening $$ without its closing $$ on the same line starts a formula block.
    if (trimmed.startsWith("$$") && !trimmed.slice(2).includes("$$")) {
      fence = "$$";
      current.push(line);
      continue;
    }
    if (trimmed === "") {
      flush();
      continue;
    }
    if (trimmed.startsWith("#")) {
      flush();
      current.push(line);
      flush();
      continue;
    }
    current.push(line);
  }
  flush();
  return blocks;
}
