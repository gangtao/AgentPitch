// markdown.js: the small part of Markdown that the tactics skill uses.
// Headings, lists, tables, code blocks, and inline code, bold, italics, links.

import { esc } from './list-row.js';

const inline = (text) => esc(text)
  .replace(/`([^`]+)`/g, '<code>$1</code>')
  .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  .replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
  .replace(/\[([^\]]+)\]\((https:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');

const cells = (line) => line.trim().replace(/^\||\|$/g, '').split('|').map((cell) => inline(cell.trim()));

export function markdown(text) {
  const lines = String(text || '').split('\n');
  const out = [];
  for (let i = 0; i < lines.length;) {
    const line = lines[i];
    const block = (test) => { const from = i; while (i < lines.length && test(lines[i])) i++; return lines.slice(from, i); };
    if (!line.trim()) { i++; } else if (line.startsWith('```')) {
      i++;
      const code = block((l) => !l.startsWith('```')).join('\n');
      i++;
      const html = window.hljs && line.includes('python') ? window.hljs.highlight(code, { language: 'python' }).value : esc(code);
      out.push(`<pre class="hljs"><code>${html}</code></pre>`);
    } else if (/^#{2,4} /.test(line)) {
      out.push(`<h3>${inline(line.replace(/^#+ /, ''))}</h3>`); i++;
    } else if (line.startsWith('|')) {
      const [head, , ...rows] = block((l) => l.startsWith('|'));
      out.push(`<table><thead><tr>${cells(head).map((c) => `<th>${c}</th>`).join('')}</tr></thead><tbody>${
        rows.map((r) => `<tr>${cells(r).map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`);
    } else if (/^(-|\d+\.) /.test(line)) {
      const tag = line.startsWith('-') ? 'ul' : 'ol';
      const items = [];
      for (const l of block((x) => /^(-|\d+\.) |^\s+\S/.test(x))) {
        if (/^(-|\d+\.) /.test(l)) items.push(l.replace(/^(-|\d+\.) /, ''));
        else items[items.length - 1] += ` ${l.trim()}`;
      }
      out.push(`<${tag}>${items.map((item) => `<li>${inline(item)}</li>`).join('')}</${tag}>`);
    } else {
      const paragraph = block((l) => l.trim() && !/^(```|#{2,4} |\||-\s|\d+\. )/.test(l)).join(' ');
      out.push(`<p>${inline(paragraph).replace(/^(Settings|Needs):/, '<strong>$1:</strong>')}</p>`);
    }
  }
  return out.join('');
}
