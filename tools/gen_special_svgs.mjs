// 手绘版式：时间线（Ch6）、两张 mindmap 章导览（Ch7 / Ch13）。
// runnable: yes
// 用法：node tools/gen_special_svgs.mjs

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { W, INK, SUB, ORANGE, PARTS, esc, wrapText, textW, header, footer, svgDoc } from './svg-kit.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);
const entries = JSON.parse(fs.readFileSync('tools/mermaid-source.json', 'utf8'));
const byIndex = new Map(entries.map((e) => [e.index, e]));

// ---------- Ch6 时间线 ----------
function timelineSvg(entry) {
  const part = PARTS[6];
  const head = header({
    badge: `Ch${entry.chapter} · 图解`, badgeColor: ORANGE,
    title: 'LLM 家族编年史：2017–2026 关键阶段', right: `Part 6 · ${part.name}`,
  });
  const items = [
    ['2017', 'Transformer', '全新的架构，后面所有 LLM 的起点'],
    ['2018', '预训练 + 微调范式', '先大量读文本，再用问答教它做事'],
    ['2019', '规模与数据同步增长', '模型更大、语料更多，路线开始分化'],
    ['2020', '规模带来新能力', '参数继续放大，出现了“涌现”的能力'],
    ['2022', '对话产品化', 'LLM 走出实验室，进入大众日常'],
    ['2023', '开放权重浪潮', '开源模型追上并形成自己的生态'],
    ['2024', '多模态与推理模型', '能看图、能听声，也会“先想再答”'],
    ['2025', '混合架构与统一路由', '不只用 Transformer，多个型号按需分派'],
    ['2026', '开闭边界反复摆动', '开放与闭源各有所长，边界仍在变化'],
  ];
  const startY = head.bottom + 16;
  const rowH = 54;
  const body = [head.svg];
  const lineX = 128;
  body.push(`<line x1="${lineX}" y1="${startY + 12}" x2="${lineX}" y2="${startY + (items.length - 1) * rowH + 34}" stroke="${part.border}" stroke-width="3"/>`);
  items.forEach(([year, title, desc], i) => {
    const cy = startY + i * rowH;
    const fill = i % 2 === 0 ? '#FFFFFF' : '#F3EEFB';
    body.push(`<rect x="28" y="${cy + 6}" width="78" height="34" rx="10" fill="${part.accent}"/>`);
    body.push(`<text x="67" y="${cy + 28}" text-anchor="middle" font-size="16" font-weight="800" fill="#FFFFFF">${year}</text>`);
    body.push(`<circle cx="${lineX}" cy="${cy + 23}" r="6" fill="#FFFFFF" stroke="${part.accent}" stroke-width="3"/>`);
    body.push(`<g filter="url(#soft)"><rect x="152" y="${cy + 2}" width="752" height="44" rx="12" fill="${fill}" stroke="${part.border}" stroke-width="1.3"/></g>`);
    body.push(`<text x="170" y="${cy + 24}" font-size="15.5" font-weight="700" fill="${INK}">${esc(title)}</text>`);
    body.push(`<text x="886" y="${cy + 24}" text-anchor="end" font-size="13" font-weight="500" fill="${SUB}">${esc(desc)}</text>`);
  });
  const contentBottom = startY + items.length * rowH + 6;
  const footerY = contentBottom + 22;
  return svgDoc({ height: footerY + 42, title: 'LLM 家族编年史：2017–2026 关键阶段', desc: '按年份排列的 LLM 关键阶段时间线', body: body.join('\n') + '\n' + footer(footerY, 'Ch6 图解') });
}

// ---------- mindmap 章导览 ----------
function mindmapCh7(entry) {
  const part = PARTS[2];
  const head = header({
    badge: `Ch${entry.chapter} · 本章导览`, badgeColor: part.accent,
    title: entry.chapterTitle, subtitle: String(entry.chapterSubtitle).replace(/\*\*|`/g, ''), right: `Part 2 · ${part.name}`,
  });
  const items = [
    ['MoE 稀疏专家', '每个 token 只让小部分专家干活，省算力'],
    ['SSM 混合架构', '用线性状态空间补注意力，长序列更省'],
    ['推理模型', '回答前先想一段：测试时多花计算换准确'],
    ['长上下文', '窗口从 4K 扩到 100K，KV cache 跟着涨'],
    ['多模态', '文本、图像、音频放进同一个模型'],
  ];
  const top = head.bottom + 20;
  const rootX = 36, rootY = top + 150;
  const body = [head.svg];
  body.push(`<g filter="url(#soft)"><rect x="${rootX}" y="${rootY}" width="200" height="94" rx="20" fill="${part.accent}"/></g>`);
  body.push(`<text x="${rootX + 100}" y="${rootY + 44}" text-anchor="middle" font-size="22" font-weight="800" fill="#FFFFFF">现代 LLM</text>`);
  body.push(`<text x="${rootX + 100}" y="${rootY + 70}" text-anchor="middle" font-size="13" font-weight="500" fill="#E9E3F4">关键变体：五条演化路线</text>`);
  const cardX = 320, cardW = 612, cardH = 66, gap = 15;
  const totalH = items.length * cardH + (items.length - 1) * gap;
  const startY = rootY + 47 - totalH / 2;
  items.forEach(([title, desc], i) => {
    const y = startY + i * (cardH + gap);
    const cy = y + cardH / 2;
    body.push(`<path d="M ${rootX + 200} ${rootY + 47} C 270 ${rootY + 47}, 270 ${cy}, ${cardX} ${cy}" fill="none" stroke="${part.accent}" stroke-width="2" opacity="0.65"/>`);
    body.push(`<circle cx="${cardX}" cy="${cy}" r="4" fill="${part.accent}"/>`);
    body.push(`<g filter="url(#soft)"><rect x="${cardX}" y="${y}" width="${cardW}" height="${cardH}" rx="14" fill="#FFFFFF" stroke="${part.border}" stroke-width="1.5"/></g>`);
    body.push(`<rect x="${cardX + 14}" y="${y + 17}" width="30" height="30" rx="15" fill="${part.bg}"/>`);
    body.push(`<text x="${cardX + 29}" y="${y + 38}" text-anchor="middle" font-size="15" font-weight="800" fill="${part.accent}">${i + 1}</text>`);
    body.push(`<text x="${cardX + 60}" y="${y + 28}" font-size="16.5" font-weight="800" fill="${INK}">${esc(title)}</text>`);
    body.push(`<text x="${cardX + 60}" y="${y + 50}" font-size="13.5" font-weight="500" fill="${SUB}">${esc(desc)}</text>`);
  });
  const contentBottom = Math.max(rootY + 94, startY + totalH);
  const footerY = contentBottom + 26;
  return svgDoc({ height: footerY + 42, title: entry.chapterTitle + ' 本章导览', desc: '现代 LLM 的五条关键变体路线', body: body.join('\n') + '\n' + footer(footerY, `Ch${entry.chapter} 本章导览`) });
}

function mindmapCh13(entry) {
  const part = PARTS[3];
  const head = header({
    badge: `Ch${entry.chapter} · 本章导览`, badgeColor: part.accent,
    title: entry.chapterTitle, subtitle: String(entry.chapterSubtitle).replace(/\*\*|`/g, ''), right: `Part 3 · ${part.name}`,
  });
  const top = head.bottom + 20;
  const body = [head.svg];
  // 根节点
  body.push(`<g filter="url(#soft)"><rect x="390" y="${top}" width="180" height="54" rx="16" fill="${part.accent}"/></g>`);
  body.push(`<text x="480" y="${top + 34}" text-anchor="middle" font-size="20" font-weight="800" fill="#FFFFFF">记忆机制</text>`);
  // 两个分支
  const panelTop = top + 98;
  const panels = [
    { x: 28, w: 500, title: '四类内容（装什么）', rows: [['工作记忆', '载体：上下文窗口'], ['情节记忆', '载体：轨迹日志'], ['语义记忆', '载体：检索库'], ['程序性记忆', '载体：项目说明文件']] },
    { x: 556, w: 376, title: '长期柜子（存多久）', rows: [['跨会话文件或数据库', '存到外面，下次还能取回来'], ['装需要长期保留的内容', '不是每句话都值得长期保存']] },
  ];
  // 连接线
  body.push(`<path d="M 440 ${top + 54} C 440 ${top + 80}, 278 ${top + 72}, 278 ${panelTop}" fill="none" stroke="${part.accent}" stroke-width="2" opacity="0.6"/>`);
  body.push(`<path d="M 520 ${top + 54} C 520 ${top + 80}, 744 ${top + 72}, 744 ${panelTop}" fill="none" stroke="${part.accent}" stroke-width="2" opacity="0.6"/>`);
  let bottom = panelTop;
  for (const p of panels) {
    const rowH = 54;
    const h = 54 + p.rows.length * rowH + 16;
    body.push(`<rect x="${p.x}" y="${panelTop}" width="${p.w}" height="${h}" rx="16" fill="${part.bg}" stroke="${part.border}" stroke-width="1.6"/>`);
    body.push(`<text x="${p.x + 18}" y="${panelTop + 32}" font-size="16" font-weight="800" fill="${part.accent}">${esc(p.title)}</text>`);
    p.rows.forEach(([t, d], i) => {
      const y = panelTop + 48 + i * rowH;
      body.push(`<rect x="${p.x + 14}" y="${y}" width="${p.w - 28}" height="44" rx="10" fill="#FFFFFF" stroke="${part.border}" stroke-width="1.2"/>`);
      body.push(`<circle cx="${p.x + 34}" cy="${y + 22}" r="4" fill="${part.accent}"/>`);
      body.push(`<text x="${p.x + 48}" y="${y + 19}" font-size="14.5" font-weight="700" fill="${INK}">${esc(t)}</text>`);
      body.push(`<text x="${p.x + 48}" y="${y + 36}" font-size="12.5" font-weight="500" fill="${SUB}">${esc(d)}</text>`);
    });
    bottom = Math.max(bottom, panelTop + h);
  }
  const footerY = bottom + 26;
  return svgDoc({ height: footerY + 42, title: entry.chapterTitle + ' 本章导览', desc: '记忆机制：四类记忆内容与长期存储', body: body.join('\n') + '\n' + footer(footerY, `Ch${entry.chapter} 本章导览`) });
}

const out = [
  [14, 'assets/images/diagrams/ch06-timeline.svg', timelineSvg(byIndex.get(14))],
  [15, 'assets/images/guides/ch07-guide.svg', mindmapCh7(byIndex.get(15))],
  [27, 'assets/images/guides/ch13-guide.svg', mindmapCh13(byIndex.get(27))],
];
for (const [idx, file, svg] of out) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, svg, 'utf8');
  console.log('已生成', file);
}