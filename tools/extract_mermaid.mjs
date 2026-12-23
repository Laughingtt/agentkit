// 提取全书 Markdown 里的全部 mermaid 块，写入 tools/mermaid-source.json。
// 后续 SVG 生成脚本只读这份清单；它是 mermaid → SVG 转换的可重跑数据源。
//
// runnable: yes
// 用法：node tools/extract_mermaid.mjs

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);

function walk(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name.startsWith('.') || ['node_modules', 'docs', 'code'].includes(e.name)) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else if (e.name.endsWith('.md')) out.push(p);
  }
  return out;
}

const entries = [];
let idx = 0;
for (const f of walk('.').sort()) {
  const text = fs.readFileSync(f, 'utf8');
  const lines = text.split('\n');
  const h1 = (text.match(/^#\s+(.+)$/m) || [])[1] || '';
  const intro = (text.match(/^>\s*一句话简介[：:]\s*(.+)$/m) || [])[1] || '';
  const mCh = /ch(\d+)/.exec(path.basename(f));
  const mPart = /part-(\d)/.exec(f);
  const chapter = mCh ? Number(mCh[1]) : 0;
  const part = mPart ? Number(mPart[1]) : 0;
  const chapterTitle = h1.replace(/^Ch\s*\d+\s*/, '').trim();
  let curH2 = '', curH3 = '';
  let fileOrdinal = 0;
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (/^##\s+/.test(l)) { curH2 = l.replace(/^##\s+/, '').trim(); curH3 = ''; }
    else if (/^###\s+/.test(l)) { curH3 = l.replace(/^###\s+/, '').trim(); }
    if (l.trim() === '```mermaid') {
      let j = i + 1;
      const block = [];
      while (j < lines.length && lines[j].trim() !== '```') { block.push(lines[j]); j++; }
      idx++; fileOrdinal++;
      const source = block.join('\n');
      const type = (block[0] || '').trim();
      const kind = /^graph|^flowchart/.test(type) ? 'flow'
        : /^sequenceDiagram/.test(type) ? 'sequence'
        : /^stateDiagram/.test(type) ? 'state'
        : /^mindmap/.test(type) ? 'mindmap'
        : /^timeline/.test(type) ? 'timeline'
        : 'unknown';
      entries.push({
        index: idx, file: f.replace(/\\/g, '/'), line: i + 1, ordinal: fileOrdinal,
        isGuide: /本章导览/.test(curH2),
        chapter, part, chapterTitle, chapterSubtitle: intro,
        h2: curH2, h3: curH3, type, kind, source,
      });
      i = j;
    }
  }
}

fs.writeFileSync('tools/mermaid-source.json', JSON.stringify(entries, null, 1), 'utf8');
const stats = {};
for (const e of entries) {
  const k = (e.isGuide ? 'guide:' : '') + e.kind;
  stats[k] = (stats[k] || 0) + 1;
}
console.log(`共 ${entries.length} 块：`, stats);