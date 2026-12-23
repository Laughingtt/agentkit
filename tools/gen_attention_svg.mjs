// 重绘 17-attention.svg：用三步卡片讲清「打分 → 变百分比 → 按比例取内容」。
// runnable: yes
// 用法：node tools/gen_attention_svg.mjs

import fs from 'node:fs';
import { W, INK, SUB, MUTE, ORANGE, esc, wrapText, textW, header, footer, svgDoc } from './svg-kit.mjs';

const C = { blue: '#4E86BD', blueBg: '#EAF2FA', blueBd: '#B7D0E8', green: '#2E7D5B', greenBg: '#E6F3EC', greenBd: '#B4D8C4', orange: '#D9772B', orangeBg: '#FFF5E6', orangeBd: '#E8A33D', purple: '#6B5B95' };
const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" text-anchor="${o.anchor || 'start'}" font-size="${o.fs || 13.5}" font-weight="${o.w || 500}" fill="${o.fill || SUB}">${esc(s)}</text>`;
const box = (x, y, w, h, o = {}) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${o.rx ?? 12}" fill="${o.fill || '#FFFFFF'}" stroke="${o.stroke || '#E1D9CA'}" stroke-width="${o.sw || 1.4}"${o.shadow ? ' filter="url(#soft)"' : ''}/>`;

const head = header({
  badge: 'Ch3 · 图解', badgeColor: ORANGE,
  title: '注意力：三步看懂每个词怎么“回头找线索”',
  subtitle: '以「小明借了小王的书，他说下周还」里的「他」为例——先不用背公式，走一遍例子就懂了',
  right: 'Part 1 · 大模型基础',
});

const parts = [head.svg];
const top = head.bottom + 12;
// 句子条
parts.push(box(28, top, 904, 54, { fill: '#FFF7EC', stroke: C.orangeBd, rx: 14 }));
parts.push(`<text x="480" y="${top + 35}" text-anchor="middle" font-size="20" font-weight="700" fill="${INK}">小明借了小王的书，<tspan font-size="23" font-weight="800" fill="${ORANGE}">他</tspan>说下周还。</text>`);
parts.push(box(676, top + 14, 240, 26, { fill: '#FFFFFF', stroke: C.orangeBd, rx: 13, sw: 1 }));
parts.push(T(796, top + 32, '「他」在问：我指的是谁？', { fs: 12.5, w: 700, fill: '#B7631F', anchor: 'middle' }));

const cardY = top + 72;
const cardW = 288, cardH = 330;
const cards = [
  { x: 28, no: '1', title: '打分：Q 和每个 K 对一对', sub: 'Q（「他」的问题）=(1,0)；K 越像 Q，分越高', color: C.blue, bg: C.blueBg, bd: C.blueBd },
  { x: 336, no: '2', title: '变成百分比：softmax', sub: '把分数转成加起来正好等于 100% 的比例', color: '#B7631F', bg: C.orangeBg, bd: C.orangeBd },
  { x: 644, no: '3', title: '按比例取内容：乘 V', sub: '每个词都有自己的内容 V，按比例混合', color: C.green, bg: C.greenBg, bd: C.greenBd },
];
cards.forEach((c) => {
  parts.push(box(c.x, cardY, cardW, cardH, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(`<circle cx="${c.x + 30}" cy="${cardY + 30}" r="14" fill="${c.color}"/>`);
  parts.push(T(c.x + 30, cardY + 35, c.no, { fs: 15, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(c.x + 54, cardY + 36, c.title, { fs: 15, w: 800, fill: INK }));
  wrapText(c.sub, cardW - 32, 12.5).forEach((l, i) => parts.push(T(c.x + 16, cardY + 64 + i * 18, l, { fs: 12.5, w: 500, fill: SUB })));
});

const rows1 = [['他', 1.0, '1.0', C.orange], ['借', 0.0, '0.0', '#9AA8BD'], ['小王', 0.5, '0.5', C.green], ['书', 0.2, '0.2', C.blue]];
const rows2 = [['他', 0.41, '41%', C.orange], ['借', 0.15, '15%', '#9AA8BD'], ['小王', 0.25, '25%', C.green], ['书', 0.19, '19%', C.blue]];

function drawRows(x, rows, isPct) {
  rows.forEach(([tok, v, label, color], i) => {
    const y = cardY + 118 + i * 46;
    parts.push(box(x + 16, y, 62, 28, { fill: isPct ? C.blueBg : '#F6F7F9', stroke: isPct ? C.blueBd : '#E1D9CA', rx: 9, sw: 1.2 }));
    parts.push(T(x + 47, y + 19, tok, { fs: 14, w: 800, fill: INK, anchor: 'middle' }));
    const trackX = x + 92, trackW = 130;
    parts.push(box(trackX, y + 7, trackW, 14, { fill: '#EEF1F5', stroke: '#EEF1F5', rx: 7, sw: 0 }));
    const wBar = Math.max(8, Math.round((isPct ? v : v) * trackW));
    parts.push(box(trackX, y + 7, wBar, 14, { fill: color, stroke: color, rx: 7, sw: 0 }));
    parts.push(T(x + 238, y + 20, label, { fs: 15, w: 800, fill: INK }));
  });
}
drawRows(28, rows1, false);
parts.push(T(44, cardY + 304, '分数越高 = 和「他」的问题越对得上', { fs: 12.5, w: 700, fill: C.blue }));

drawRows(336, rows2, true);
parts.push(T(352, cardY + 304, '四份加起来正好等于 100%', { fs: 12.5, w: 700, fill: '#B7631F' }));

// 第三步卡片内容
const x3 = 644;
parts.push(T(x3 + 16, cardY + 108, '新「他」（混合后的表示）=', { fs: 14, w: 800, fill: INK }));
const mix = [['41%', 'V(他)', C.orange, 0.41], ['25%', 'V(小王)', C.green, 0.25], ['19%', 'V(书)', C.blue, 0.19], ['15%', 'V(借)', '#9AA8BD', 0.15]];
mix.forEach(([pct, v, color, val], i) => {
  const y = cardY + 128 + i * 34;
  parts.push(box(x3 + 16, y, 48, 24, { fill: color, stroke: color, rx: 8, sw: 0 }));
  parts.push(T(x3 + 40, y + 17, pct, { fs: 12.5, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(x3 + 72, y + 17, '× ' + v, { fs: 13.5, w: 700, fill: INK }));
  parts.push(box(x3 + 190, y + 6, Math.round(val * 70), 12, { fill: color, stroke: color, rx: 6, sw: 0 }));
});
parts.push(box(x3 + 16, cardY + 272, 256, 42, { fill: '#F3EEFB', stroke: '#CFC3E5', rx: 10, sw: 1.2 }));
parts.push(T(x3 + 144, cardY + 290, '不是只挑一个词，而是把大家的内容', { fs: 11.5, w: 600, fill: SUB, anchor: 'middle' }));
parts.push(T(x3 + 144, cardY + 307, '按比例混进来 → 得到语境里的「他」', { fs: 11.5, w: 700, fill: '#5B3F8C', anchor: 'middle' }));

// 底部公式条
const by = cardY + cardH + 18;
parts.push(box(28, by, 904, 58, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
parts.push(T(48, by + 36, 'Attention(Q, K, V) = softmax( Q·Kᵀ / √d_k ) · V', { fs: 16.5, w: 800, fill: '#FFFFFF' }));
parts.push(T(912, by + 25, '① Q·Kᵀ = 打分', { fs: 12.5, w: 600, fill: '#C9D6E3', anchor: 'end' }));
parts.push(T(912, by + 44, '② softmax = 变百分比　③ × V = 混合内容', { fs: 12.5, w: 600, fill: '#C9D6E3', anchor: 'end' }));

const footerY = by + 58 + 24;
const svg = svgDoc({
  height: footerY + 42,
  title: '注意力：三步看懂每个词怎么回头找线索',
  desc: '以「他」为例：用 Q 和每个词的 K 打分，softmax 变成百分比，再按比例混合每个词的 V。',
  body: parts.join('\n') + '\n' + footer(footerY, 'Ch3 图解'),
});
fs.writeFileSync('assets/images/17-attention.svg', svg, 'utf8');
console.log('已生成 assets/images/17-attention.svg');