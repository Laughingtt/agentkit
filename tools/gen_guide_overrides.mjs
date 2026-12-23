// 为结构复杂、自动版式容易拥挤的章节导览，生成清晰的双列「章节要点卡」版式。
// runnable: yes
// 用法：node tools/gen_guide_overrides.mjs

import fs from 'node:fs';
import path from 'node:path';
import { W, INK, SUB, ORANGE, PARTS, esc, wrapText, textW, header, footer, svgDoc } from './svg-kit.mjs';

const CHAPTERS = [3, 9, 11, 12, 14, 15, 16, 17, 19, 21, 23, 24, 26, 27, 34, 35, 37, 39, 40];

function findFile(ch) {
  const dirs = fs.readdirSync('.').filter((d) => /^part-\d/.test(d));
  for (const d of dirs) {
    const f = fs.readdirSync(d).find((x) => new RegExp(`^ch${String(ch).padStart(2, '0')}-`).test(x));
    if (f) return `${d}/${f}`;
  }
  return null;
}

for (const ch of CHAPTERS) {
  const file = findFile(ch);
  if (!file) { console.warn('找不到章', ch); continue; }
  const text = fs.readFileSync(file, 'utf8');
  const partNo = Number(/part-(\d)/.exec(file)[1]);
  const part = PARTS[partNo];
  const h1 = (text.match(/^#\s+(.+)$/m) || [])[1] || '';
  const title = h1.replace(/^Ch\s*\d+\s*/, '').trim();
  const intro = (text.match(/^>\s*一句话简介[：:]\s*(.+)$/m) || [])[1] || '';
  const sections = [];
  for (const rawLine of text.split('\n')) {
    const line = rawLine.replace(/\r$/, '');
    const m = /^##\s+(.+)$/.exec(line);
    if (!m) continue;
    const h = m[1].trim();
    if (/^(本章目标|本章导览|本章小结|本章参考|读完只要记住)/.test(h)) continue;
    if (/^(Part \d|配套|本节|先看|三种常见)/.test(h)) continue;
    sections.push(h.replace(/\*\*|`/g, '').replace(/（选读 \/ 进阶）/g, '').trim());
  }
  if (!sections.length) { console.warn('无小节', ch); continue; }
  const head = header({
    badge: `Ch${ch} · 本章导览`, badgeColor: part.accent, title,
    subtitle: intro.replace(/\*\*|`/g, ''), right: `Part ${partNo} · ${part.name}`,
  });
  const cardW = 440, gap = 14, rowH = 68;
  const rows = Math.ceil(sections.length / 2);
  const top = head.bottom + 14;
  const body = [head.svg];
  sections.forEach((s, i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 28 + col * (cardW + 24);
    const y = top + row * (rowH + gap);
    // 冒号拆主/副标题
    const m = /^(.*?)[：:]\s*(.+)$/.exec(s);
    const main = m ? m[1] : s;
    const sub = m ? m[2] : '';
    const mainLines = wrapText(main, cardW - 56, 15.5, true).slice(0, 2);
    const subLines = sub ? wrapText(sub, cardW - 56, 13, false).slice(0, 2) : [];
    const h = mainLines.length * 21 + subLines.length * 18 + 24;
    body.push(`<g filter="url(#soft)"><rect x="${x}" y="${y}" width="${cardW}" height="${h}" rx="14" fill="#FFFFFF" stroke="#E1D9CA" stroke-width="1.4"/></g>`);
    body.push(`<rect x="${x}" y="${y + 12}" width="6" height="${h - 24}" rx="3" fill="${part.accent}"/>`);
    body.push(`<circle cx="${x + 34}" cy="${y + 26}" r="13" fill="${part.bg}" stroke="${part.border}" stroke-width="1.2"/>`);
    body.push(`<text x="${x + 34}" y="${y + 31}" text-anchor="middle" font-size="13" font-weight="800" fill="${part.accent}">${i + 1}</text>`);
    let ty = y + 31;
    mainLines.forEach((l) => { body.push(`<text x="${x + 58}" y="${ty}" font-size="15.5" font-weight="700" fill="${INK}">${esc(l)}</text>`); ty += 21; });
    subLines.forEach((l) => { body.push(`<text x="${x + 58}" y="${ty - 2}" font-size="13" font-weight="500" fill="${SUB}">${esc(l)}</text>`); ty += 18; });
  });
  // 重新计算每行实际高度，避免冒号双行卡片超出下一行
  let bottom = top;
  sections.forEach((s, i) => {
    const row = Math.floor(i / 2);
    const m = /^(.*?)[：:]\s*(.+)$/.exec(s);
    const mainLines = wrapText(m ? m[1] : s, cardW - 56, 15.5, true).slice(0, 2);
    const subLines = m ? wrapText(m[2], cardW - 56, 13, false).slice(0, 2) : [];
    const h = mainLines.length * 21 + subLines.length * 18 + 24;
    const y = top + row * (rowH + gap);
    bottom = Math.max(bottom, Math.min(top + (Math.floor((sections.length - 1) / 2) + 1) * (rowH + gap), y + h));
  });
  // 用固定行高重排：如果某行有双行卡片，按最大高度移动后续行
  // 上面已经按固定 rowH 排布，为了保持简单，统一给每行 82px 间距并重画更稳妥：
  // 重新生成（简化：所有行按 rowH=82 重排）
  body.length = 1; // 只保留 head.svg
  const rowH2 = 82;
  sections.forEach((s, i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 28 + col * (cardW + 24);
    const y = top + row * (rowH2 + gap);
    const m = /^(.*?)[：:]\s*(.+)$/.exec(s);
    const mainLines = wrapText(m ? m[1] : s, cardW - 56, 15.5, true).slice(0, 2);
    const subLines = m ? wrapText(m[2], cardW - 56, 13, false).slice(0, 2) : [];
    const h = mainLines.length * 21 + subLines.length * 18 + 24;
    body.push(`<g filter="url(#soft)"><rect x="${x}" y="${y}" width="${cardW}" height="${h}" rx="14" fill="#FFFFFF" stroke="#E1D9CA" stroke-width="1.4"/></g>`);
    body.push(`<rect x="${x}" y="${y + 12}" width="6" height="${h - 24}" rx="3" fill="${part.accent}"/>`);
    body.push(`<circle cx="${x + 34}" cy="${y + 26}" r="13" fill="${part.bg}" stroke="${part.border}" stroke-width="1.2"/>`);
    body.push(`<text x="${x + 34}" y="${y + 31}" text-anchor="middle" font-size="13" font-weight="800" fill="${part.accent}">${i + 1}</text>`);
    let ty = y + 31;
    mainLines.forEach((l) => { body.push(`<text x="${x + 58}" y="${ty}" font-size="15.5" font-weight="700" fill="${INK}">${esc(l)}</text>`); ty += 21; });
    subLines.forEach((l) => { body.push(`<text x="${x + 58}" y="${ty - 2}" font-size="13" font-weight="500" fill="${SUB}">${esc(l)}</text>`); ty += 18; });
  });
  const contentBottom = top + rows * (rowH2 + gap) - gap;
  const footerY = contentBottom + 24;
  const svg = svgDoc({ height: footerY + 42, title: `${title} 本章导览`, desc: `Ch${ch} ${title} 本章内容要点`, body: body.join('\n') + '\n' + footer(footerY, `Ch${ch} 本章导览`) });
  fs.writeFileSync(`assets/images/guides/ch${String(ch).padStart(2, '0')}-guide.svg`, svg, 'utf8');
  console.log(`Ch${ch} 导览：${sections.length} 个要点`);
}