// 探索 SVG 生成脚本共用的绘图工具：文字测量/换行、配色、页头页脚、圆角卡片等。
// 目的：让 100+ 张新图解自动保持同一套视觉语言（米色底、深蓝标题、圆角卡片、细连接线）。

export const W = 960;
export const BG = '#F7F3EA';
export const INK = '#17324D';
export const SUB = '#5F7286';
export const MUTE = '#8A97A8';
export const LINE = '#DDD5C5';
export const FONT = `"PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Hiragino Sans GB",sans-serif`;

export const PARTS = {
  1: { name: '大模型基础', accent: '#4E86BD', bg: '#EAF2FA', border: '#B7D0E8' },
  2: { name: '大模型与 Agent 的演进', accent: '#6B5B95', bg: '#F2EEF8', border: '#CFC3E5' },
  3: { name: 'Agent 原理', accent: '#2E7D5B', bg: '#E6F3EC', border: '#B4D8C4' },
  4: { name: 'Harness 工程', accent: '#D9772B', bg: '#FCEEDF', border: '#EEC3A0' },
  5: { name: 'Agent 功能实现', accent: '#4E86BD', bg: '#EAF2FA', border: '#B7D0E8' },
  6: { name: '工业落地', accent: '#6B5B95', bg: '#F2EEF8', border: '#CFC3E5' },
  7: { name: '实战与进阶', accent: '#2E7D5B', bg: '#E6F3EC', border: '#B4D8C4' },
};

export const ORANGE = '#D9772B';

export function esc(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/** 近似字宽：中文 1em，ASCII 约 0.57em，空格/标点略窄。 */
export function textW(s, fs, bold = false) {
  let w = 0;
  for (const ch of String(s)) {
    if (/[\u3000-\u9fff\uff00-\uffef]/.test(ch)) w += fs * (bold ? 1.02 : 1);
    else if (/\s/.test(ch)) w += fs * 0.36;
    else if (/[·•]/.test(ch)) w += fs * 0.5;
    else w += fs * (bold ? 0.6 : 0.56);
  }
  return w;
}

/** 按像素宽度折行；遇到长英文串按词尽量断开。 */
export function wrapText(text, maxW, fs, bold = false) {
  const out = [];
  for (const raw of String(text).split('\n')) {
    const s = raw.trim();
    if (!s) continue;
    // 先按可见字符切分，中文每个字一段，连续英文/数字合成一段
    const tokens = s.match(/[A-Za-z0-9_@.+\-\/:=<>]+|\s+|./gu) || [];
    let line = '';
    for (const tok of tokens) {
      const cand = line + tok;
      if (line && textW(cand, fs, bold) > maxW) {
        out.push(line.trimEnd());
        line = tok.trimStart();
      } else line = cand;
    }
    if (line.trim()) out.push(line.trimEnd());
  }
  return out.length ? out : [''];
}

export function header({ badge, badgeColor = ORANGE, title, subtitle = '', right = '', titleMaxW = W - 56 }) {
  const g = [];
  const bw = Math.ceil(textW(badge, 13, true) + 26);
  g.push(`  <rect x="28" y="22" width="${bw}" height="26" rx="13" fill="${badgeColor}"/>`);
  g.push(`  <text x="${28 + bw / 2}" y="40" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">${esc(badge)}</text>`);
  if (right) g.push(`  <text x="${W - 28}" y="40" text-anchor="end" font-size="13.5" font-weight="600" fill="#93A0B0">${esc(right)}</text>`);
  const titleFs = textW(title, 27, true) > titleMaxW ? 23 : 27;
  const titleLines = wrapText(title, titleMaxW, titleFs, true);
  let y = 78;
  for (const l of titleLines) {
    g.push(`  <text x="28" y="${y}" font-size="${titleFs}" font-weight="800" fill="${INK}">${esc(l)}</text>`);
    y += titleFs + 6;
  }
  const subLines = subtitle ? wrapText(subtitle, W - 56, 15) : [];
  for (const l of subLines) {
    g.push(`  <text x="28" y="${y + 2}" font-size="15" font-weight="500" fill="${SUB}">${esc(l)}</text>`);
    y += 21;
  }
  return { svg: g.join('\n'), bottom: y + 16 };
}

export function footer(y, right = '') {
  const out = [];
  out.push(`  <line x1="28" y1="${y}" x2="${W - 28}" y2="${y}" stroke="${LINE}" stroke-width="1.4"/>`);
  out.push(`  <text x="28" y="${y + 21}" font-size="12.5" font-weight="500" fill="${MUTE}">Agent 原理及实践 · 可视化图解</text>`);
  if (right) out.push(`  <text x="${W - 28}" y="${y + 21}" text-anchor="end" font-size="12.5" font-weight="500" fill="${MUTE}">${esc(right)}</text>`);
  return out.join('\n');
}

export function svgDoc({ height, title, desc, body, bg = BG }) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${height}" width="${W}" height="${height}" role="img" aria-labelledby="t d">
  <title id="t">${esc(title)}</title>
  <desc id="d">${esc(desc)}</desc>
  <defs>
    <style>
      text { font-family: ${FONT}; }
    </style>
    <filter id="soft" x="-12%" y="-12%" width="124%" height="130%">
      <feDropShadow dx="0" dy="2.5" stdDeviation="3.5" flood-color="#17324D" flood-opacity="0.08"/>
    </filter>
    <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="11" markerHeight="11" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" fill="#7D8BA1"/>
    </marker>
    <marker id="arr-s" viewBox="0 0 10 10" refX="2" refY="5" markerUnits="userSpaceOnUse" markerWidth="11" markerHeight="11" orient="auto">
      <path d="M10,0 L0,5 L10,10 z" fill="#7D8BA1"/>
    </marker>
    <marker id="arr-o" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="11" markerHeight="11" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" fill="${ORANGE}"/>
    </marker>
  </defs>
  <rect width="${W}" height="${height}" fill="${bg}"/>
  <circle cx="${W - 36}" cy="24" r="150" fill="#EFE7D8" opacity="0.42"/>
${body}
</svg>
`;
}

/** 画一个圆角文字标签，返回 svg 片段与宽高。调用方给出中心点。 */
export function pill({ cx, cy, text, fs = 12.5, fill = '#FFFFFF', stroke = '#E1D9CA', color = SUB, bold = 500, padX = 8, h = 22, maxW = 9999 }) {
  const lines = wrapText(text, maxW - padX * 2, fs, bold === 700);
  const w = Math.ceil(Math.max(...lines.map((l) => textW(l, fs, bold === 700))) + padX * 2);
  const hh = Math.max(h, lines.length * (fs + 3) + 6);
  const x = cx - w / 2, y = cy - hh / 2;
  const parts = [`<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w}" height="${hh}" rx="${Math.min(11, hh / 2)}" fill="${fill}" stroke="${stroke}" stroke-width="1.2"/>`];
  lines.forEach((l, i) => {
    parts.push(`<text x="${cx.toFixed(1)}" y="${(y + 12 + i * (fs + 3) + (fs - 12) * 0.35).toFixed(1)}" text-anchor="middle" font-size="${fs}" font-weight="${bold}" fill="${color}">${esc(l)}</text>`);
  });
  return { svg: parts.join('\n'), w, h: hh };
}

export function pathRound(points, r = 10) {
  // 给折线生成带圆角的 path d
  let d = `M ${points[0][0]} ${points[0][1]}`;
  for (let i = 1; i < points.length; i++) {
    const [x, y] = points[i];
    if (i === points.length - 1) { d += ` L ${x} ${y}`; break; }
    const [px, py] = points[i - 1];
    const [nx, ny] = points[i + 1];
    const dx1 = Math.sign(x - px), dy1 = Math.sign(y - py);
    const dx2 = Math.sign(nx - x), dy2 = Math.sign(ny - y);
    const len1 = Math.abs(x - px) + Math.abs(y - py);
    const len2 = Math.abs(nx - x) + Math.abs(ny - y);
    const rr = Math.min(r, len1 / 2, len2 / 2);
    d += ` L ${x - dx1 * rr} ${y - dy1 * rr} Q ${x} ${y} ${x + dx2 * rr} ${y + dy2 * rr}`;
  }
  return d;
}