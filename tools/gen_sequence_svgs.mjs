// 把 mermaid sequenceDiagram 块渲染成统一风格的 SVG 时序图。
// runnable: yes
// 用法：node tools/gen_sequence_svgs.mjs

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { W, INK, SUB, ORANGE, PARTS, esc, wrapText, textW, header, footer, svgDoc } from './svg-kit.mjs';
import { BODY_META } from './diagram-meta.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);
const entries = JSON.parse(fs.readFileSync('tools/mermaid-source.json', 'utf8'));

function clean(s) {
  return String(s).replace(/<br\s*\/?>/gi, '\n').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').trim();
}

function parseSeq(src) {
  const lines = src.split('\n').map((l) => l.trim()).filter(Boolean);
  const participants = [];
  const rows = [];
  const blocks = [];
  const stack = [];
  for (const line of lines.slice(1)) {
    if (!line || line.startsWith('%%')) continue;
    let m = /^participant\s+(\S+)\s+as\s+(.+)$/.exec(line);
    if (m) { participants.push({ id: m[1], name: m[2].trim() }); continue; }
    m = /^participant\s+(\S+)$/.exec(line);
    if (m) { participants.push({ id: m[1], name: m[1] }); continue; }
    m = /^Note\s+over\s+([^:]+):\s*(.*)$/.exec(line);
    if (m) {
      const ids = m[1].split(',').map((x) => x.trim());
      rows.push({ kind: 'note', ids, text: clean(m[2]) });
      continue;
    }
    m = /^alt\s+(.*)$/.exec(line);
    if (m) {
      const b = { startRow: rows.length, branches: [{ cond: m[1], startRow: rows.length }], endRow: 0 };
      blocks.push(b);
      stack.push(b);
      continue;
    }
    m = /^else\s*(.*)$/.exec(line);
    if (m && stack.length) {
      const b = stack[stack.length - 1];
      b.branches.push({ cond: m[1], startRow: rows.length });
      continue;
    }
    if (line === 'end' && stack.length) {
      const b = stack.pop();
      b.endRow = rows.length;
      continue;
    }
    m = /^([A-Za-z0-9_\u4e00-\u9fff]+)\s*(-->>|->>)\s*([A-Za-z0-9_\u4e00-\u9fff]+)\s*:\s*(.*)$/.exec(line);
    if (m) {
      rows.push({ kind: 'msg', from: m[1], to: m[3], dashed: m[2] === '-->>', text: clean(m[4]) });
      continue;
    }
    console.warn('未识别 sequence 行:', line);
  }
  return { participants, rows, blocks };
}

function renderSeq(entry) {
  const part = PARTS[entry.part] || PARTS[1];
  const meta = BODY_META[entry.index];
  const title = meta?.title || entry.h3 || entry.h2 || `Ch${entry.chapter} 时序`;
  const badge = `Ch${entry.chapter} · 图解`;
  const head = header({ badge, badgeColor: ORANGE, title, right: `Part ${entry.part} · ${part.name}` });
  const { participants, rows, blocks } = parseSeq(entry.source);
  const N = participants.length;
  const pIndex = new Map(participants.map((p, i) => [p.id, i]));
  const boxWs = participants.map((p) => Math.max(92, Math.ceil(textW(p.name, 14, true) + 28)));
  const maxBoxW = Math.max(...boxWs, 92);
  const leftEdge = Math.max(96, maxBoxW / 2 + 20);
  const xs = participants.map((_, i) => N === 1 ? W / 2 : leftEdge + i * ((W - leftEdge * 2) / (N - 1)));

  const topY = head.bottom + 14;
  const boxH = 38;
  const rowStart = topY + boxH + 28;

  // 逐行计算高度与位置
  let y = rowStart;
  for (const r of rows) {
    r.y = y;
    if (r.kind === 'msg') {
      const xi = pIndex.get(r.from), xj = pIndex.get(r.to);
      if (xi == null || xj == null) { r.skip = true; r.h = 10; y += 10; continue; }
      const span = Math.abs(xs[xj] - xs[xi]);
      if (xi === xj) {
        const rightAvail = W - (xs[xi] + 46) - 22;
        const leftAvail = xs[xi] - 22 - 14;
        r.side = rightAvail >= 110 ? 'right' : 'left';
        const avail = r.side === 'right' ? rightAvail : leftAvail;
        r.lines = wrapText(r.text, Math.min(230, Math.max(90, avail)), 13.5);
        r.h = Math.max(40, r.lines.length * 18 + 20);
      } else {
        const maxW = Math.max(150, span - 36);
        r.lines = wrapText(r.text, maxW, 13.5);
        r.h = Math.max(40, r.lines.length * 18 + 26);
      }
    } else if (r.kind === 'note') {
      const idxs = r.ids.map((id) => pIndex.get(id)).filter((v) => v != null);
      const x1 = Math.min(...idxs.map((i) => xs[i])), x2 = Math.max(...idxs.map((i) => xs[i]));
      r.x1 = x1 - 78; r.x2 = x2 + 78; r.w = Math.max(150, r.x2 - r.x1);
      r.lines = wrapText(r.text, r.w - 24, 13);
      r.h = r.lines.length * 18 + 18;
    }
    y += r.h;
  }
  const lifeBottom = y + 6;

  // 帧（alt / else）
  const frameSvgs = [];
  for (const b of blocks) {
    const first = rows[b.startRow], last = rows[b.endRow - 1];
    if (!first || !last) continue;
    const fx = 40, fw = W - 80;
    const fy = first.y - 8, fh = last.y + last.h - first.y + 12;
    frameSvgs.push(`<rect x="${fx}" y="${fy}" width="${fw}" height="${fh}" rx="8" fill="none" stroke="#B7C3D3" stroke-width="1.3" stroke-dasharray="5 4"/>`);
    b.branches.forEach((br, bi) => {
      const row = rows[br.startRow];
      const by = row ? row.y : fy;
      if (bi > 0) frameSvgs.push(`<line x1="${fx}" y1="${by - 4}" x2="${fx + fw}" y2="${by - 4}" stroke="#B7C3D3" stroke-width="1.1" stroke-dasharray="4 4"/>`);
      const tag = `${bi === 0 ? 'alt' : 'else'}${br.cond ? ' [' + br.cond + ']' : ''}`;
      const tw = Math.ceil(textW(tag, 11.5, true) + 14);
      frameSvgs.push(`<rect x="${fx + 10}" y="${by + 2}" width="${tw}" height="19" rx="6" fill="${bi === 0 ? '#EAF2FA' : '#FFF5E6'}" stroke="${bi === 0 ? '#B7D0E8' : '#E8A33D'}" stroke-width="1"/>`);
      frameSvgs.push(`<text x="${fx + 17}" y="${by + 16}" font-size="11.5" font-weight="700" fill="${bi === 0 ? '#1F4E79' : '#8A4B12'}">${esc(tag)}</text>`);
    });
  }

  // 参与者与生命线
  const partSvgs = [];
  const lifeSvgs = [];
  participants.forEach((p, i) => {
    const w = boxWs[i];
    const x = xs[i] - w / 2;
    partSvgs.push(`<g filter="url(#soft)"><rect x="${x}" y="${topY}" width="${w}" height="${boxH}" rx="12" fill="${part.bg}" stroke="${part.accent}" stroke-width="1.6"/></g>`);
    partSvgs.push(`<text x="${xs[i]}" y="${topY + 24}" text-anchor="middle" font-size="14" font-weight="700" fill="${INK}">${esc(p.name)}</text>`);
    lifeSvgs.push(`<line x1="${xs[i]}" y1="${topY + boxH}" x2="${xs[i]}" y2="${lifeBottom}" stroke="${part.border}" stroke-width="1.8" stroke-dasharray="4 5"/>`);
  });

  // 消息与注记
  const rowSvgs = [];
  for (const r of rows) {
    if (r.skip) continue;
    if (r.kind === 'msg') {
      const xi = pIndex.get(r.from), xj = pIndex.get(r.to);
      const x1 = xs[xi], x2 = xs[xj];
      if (xi === xj) {
        const ay = r.y + 16;
        rowSvgs.push(`<path d="M ${x1} ${ay} H ${x1 + 34} V ${ay + 20} H ${x1 + 3}" fill="none" stroke="#7D8BA1" stroke-width="1.8" stroke-linecap="round" marker-end="url(#arr)" ${r.dashed ? 'stroke-dasharray="5 4"' : ''}/>`);
        r.lines.forEach((l, i) => rowSvgs.push(r.side === 'left'
          ? `<text x="${x1 - 14}" y="${ay + 4 + i * 18}" text-anchor="end" font-size="13.5" font-weight="500" fill="${SUB}">${esc(l)}</text>`
          : `<text x="${x1 + 46}" y="${ay + 4 + i * 18}" font-size="13.5" font-weight="500" fill="${SUB}">${esc(l)}</text>`));
      } else {
        const lines = r.lines;
        const ay = r.y + lines.length * 18 + 10;
        const cx = (x1 + x2) / 2;
        const dir = x2 > x1 ? 1 : -1;
        rowSvgs.push(`<line x1="${x1}" y1="${ay}" x2="${x2 - dir * 4}" y2="${ay}" stroke="#7D8BA1" stroke-width="1.8" stroke-linecap="round" marker-end="url(#arr)" ${r.dashed ? 'stroke-dasharray="5 4"' : ''}/>`);
        lines.forEach((l, i) => rowSvgs.push(`<text x="${cx}" y="${r.y + 14 + i * 18}" text-anchor="middle" font-size="13.5" font-weight="500" fill="${SUB}">${esc(l)}</text>`));
      }
    } else {
      rowSvgs.push(`<rect x="${r.x1}" y="${r.y + 2}" width="${r.w}" height="${r.h}" rx="9" fill="#FFF7DC" stroke="#E6CE8B" stroke-width="1.3"/>`);
      r.lines.forEach((l, i) => rowSvgs.push(`<text x="${r.x1 + r.w / 2}" y="${r.y + 20 + i * 18}" text-anchor="middle" font-size="13" font-weight="500" fill="#6B5A2E">${esc(l)}</text>`));
    }
  }

  const footerY = Math.max(lifeBottom + 20, head.bottom + 120);
  const height = footerY + 42;
  const body = [head.svg, ...frameSvgs, ...lifeSvgs, ...rowSvgs, ...partSvgs, footer(footerY, `Ch${entry.chapter} 图解`)].join('\n');
  return svgDoc({ height, title, desc: `${title}（时序图）`, body });
}

let n = 0;
for (const entry of entries) {
  if (entry.kind !== 'sequence') continue;
  const meta = BODY_META[entry.index];
  if (!meta) { console.warn('缺 meta', entry.index); continue; }
  fs.mkdirSync('assets/images/diagrams', { recursive: true });
  fs.writeFileSync(`assets/images/diagrams/${meta.slug}.svg`, renderSeq(entry), 'utf8');
  n++;
}
console.log(`sequence 生成完成：${n} 张`);