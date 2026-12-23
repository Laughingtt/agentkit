// 新增概念解释图（Part 1 重点：神经元、激活函数、反向传播、损失、正则化、归一化、
// 分词/BPE、缩放定律、SFT、LoRA、灾难性遗忘、DPO）。全部 960px 宽、大字号、少文字。
// runnable: yes
// 用法：node tools/gen_concept_svgs.mjs

import fs from 'node:fs';
import { W, INK, SUB, MUTE, ORANGE, esc, wrapText, textW, header, footer, svgDoc } from './svg-kit.mjs';

const OUT = 'assets/images/concepts';
fs.mkdirSync(OUT, { recursive: true });

const C = { blue: '#4E86BD', blueBg: '#EAF2FA', blueBd: '#B7D0E8', green: '#2E7D5B', greenBg: '#E6F3EC', greenBd: '#B4D8C4', orange: '#D9772B', orangeBg: '#FFF5E6', orangeBd: '#E8A33D', purple: '#6B5B95', purpleBg: '#F2EEF8', purpleBd: '#CFC3E5' };

function T(x, y, s, { fs = 14, w = 500, fill = SUB, anchor = 'start' } = {}) {
  return `<text x="${x}" y="${y}" text-anchor="${anchor}" font-size="${fs}" font-weight="${w}" fill="${fill}">${esc(s)}</text>`;
}
function box(x, y, w, h, { fill = '#FFFFFF', stroke = '#E1D9CA', rx = 14, sw = 1.5, shadow = false } = {}) {
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${shadow ? ' filter="url(#soft)"' : ''}/>`;
}
function arrow(x1, y1, x2, y2, { color = '#7D8BA1', dashed = false, marker = 'arr', sw = 2 } = {}) {
  return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${color}" stroke-width="${sw}" stroke-linecap="round"${dashed ? ' stroke-dasharray="5 4"' : ''} marker-end="url(#${marker})"/>`;
}
function chip(x, y, text, { fs = 13, fill = '#FFFFFF', stroke = '#D9D2C3', color = INK, padX = 10, h = 28, bold = 700 } = {}) {
  const w = Math.ceil(textW(text, fs, bold === 700) + padX * 2);
  return { w, svg: `${box(x, y, w, h, { fill, stroke, rx: h / 2, sw: 1.3 })}${T(x + w / 2, y + h / 2 + fs * 0.35, text, { fs, w: bold, fill: color, anchor: 'middle' })}` };
}
function make(part, title, subtitle, badgeSuffix, fn) {
  const head = header({ badge: `Ch${part === 1 ? '2' : part === 4 ? '4' : '5'} · ${badgeSuffix}`, badgeColor: ORANGE, title, subtitle });
  const body = [head.svg, fn(head)];
  const bbox = body.join('\n');
  // 内容底部由函数自行约定：返回 {parts, bottom}
  return { head, bbox };
}

// 统一封装：fn 返回 {parts:[], bottom}
function build(chLabel, title, subtitle, fn) {
  const head = header({ badge: `Ch${chLabel} · 图解`, badgeColor: ORANGE, title, subtitle });
  const res = fn(head);
  const footerY = res.bottom + 24;
  return svgDoc({ height: footerY + 42, title, desc: subtitle || title, body: [head.svg, ...res.parts, footer(footerY, `Ch${chLabel} 图解`)].join('\n') });
}
const save = (name, svg) => { fs.writeFileSync(`${OUT}/${name}.svg`, svg, 'utf8'); console.log('已生成', name); };

// ================= 1. 神经元与 MLP =================
save('ch02-neuron', build('2', '神经元：把输入加权求和，再过一道开关', '每个输入乘自己的权重、加上偏置，经过激活函数得到输出；多个神经元叠成层，就是多层感知机（MLP）', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 左：单个神经元
  parts.push(box(28, y0, 520, 330, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(50, y0 + 34, '一个神经元在算什么', { fs: 18, w: 800, fill: INK }));
  const inputs = [['x₁', '4', 78], ['x₂', '2', 148], ['x₃', '5', 218]];
  inputs.forEach(([x, v, yy], i) => {
    parts.push(box(50, y0 + yy, 70, 42, { fill: C.blueBg, stroke: C.blueBd, rx: 10 }));
    parts.push(T(85, y0 + yy + 27, `${x}=${v}`, { fs: 15, w: 700, fill: INK, anchor: 'middle' }));
    parts.push(T(140, y0 + yy + 26, `× w${i + 1}`, { fs: 13.5, w: 600, fill: SUB }));
    parts.push(arrow(190, y0 + yy + 21, 272, y0 + 168, { color: '#7D8BA1' }));
  });
  parts.push(`<circle cx="310" cy="${y0 + 168}" r="46" fill="${C.orangeBg}" stroke="${C.orangeBd}" stroke-width="2"/>`);
  parts.push(T(310, y0 + 162, 'Σ 求和', { fs: 15, w: 800, fill: '#8A4B12', anchor: 'middle' }));
  parts.push(T(310, y0 + 183, '+ b', { fs: 14, w: 700, fill: '#8A4B12', anchor: 'middle' }));
  parts.push(T(310, y0 + 244, '结果：4×2 + 2×0.5 + 5×(−1) + 3 = 7', { fs: 13.5, w: 600, fill: SUB, anchor: 'middle' }));
  parts.push(arrow(356, y0 + 168, 408, y0 + 168, { color: ORANGE, marker: 'arr-o' }));
  parts.push(box(410, y0 + 136, 108, 64, { fill: C.greenBg, stroke: C.greenBd, rx: 14 }));
  parts.push(T(464, y0 + 164, '激活函数 σ', { fs: 13.5, w: 700, fill: C.green, anchor: 'middle' }));
  parts.push(T(464, y0 + 184, '（下一步讲）', { fs: 12, w: 500, fill: SUB, anchor: 'middle' }));
  parts.push(arrow(518, y0 + 168, 540, y0 + 168, {}));
  parts.push(T(560, y0 + 172, 'y', { fs: 20, w: 800, fill: INK }));

  // 右：MLP
  const rx = 572, rw = 360;
  parts.push(box(rx, y0, rw, 330, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(rx + 20, y0 + 34, '叠成多层：1 → 32 → 32 → 1', { fs: 18, w: 800, fill: INK }));
  const layers = [[rx + 40, '输入层', '1 个数字'], [rx + 130, '隐藏层', '32 个神经元'], [rx + 220, '隐藏层', '32 个神经元'], [rx + 310, '输出层', '1 个数字']];
  layers.forEach(([x, name, sub], i) => {
    parts.push(`<rect x="${x}" y="${y0 + 70}" width="60" height="120" rx="14" fill="#FFFFFF" stroke="${C.blue}" stroke-width="1.6"/>`);
    for (let k = 0; k < 4; k++) parts.push(`<circle cx="${x + 30}" cy="${y0 + 90 + k * 26}" r="6" fill="${C.blueBg}" stroke="${C.blue}" stroke-width="1.3"/>`);
    parts.push(T(x + 30, y0 + 216, name, { fs: 12.5, w: 700, fill: INK, anchor: 'middle' }));
    parts.push(T(x + 30, y0 + 234, sub, { fs: 11.5, w: 500, fill: SUB, anchor: 'middle' }));
    if (i < 3) parts.push(arrow(x + 64, y0 + 130, x + 86, y0 + 130, { color: '#7D8BA1' }));
  });
  parts.push(T(rx + 20, y0 + 278, '为什么要有激活函数？', { fs: 14, w: 800, fill: C.blue }));
  parts.push(T(rx + 20, y0 + 300, '没有它，多层线性叠加 = 一层线性；', { fs: 13, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 318, '有了非线性，网络才能拟合弯曲的规律。', { fs: 13, w: 500, fill: SUB }));

  // 底部一句话
  const by = y0 + 352;
  parts.push(box(28, by, 904, 48, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 30, '一句话：神经元 = 加权求和 + 偏置 + 非线性激活；层数变多就叫“深度”', { fs: 15, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 48 };
}));

// ================= 2. 激活函数 =================
save('ch02-activation', build('2', '激活函数：给网络加上“弯折”的能力', 'ReLU 一刀切、GELU 平滑过渡、Softmax 把一串分数变成概率——三张图看懂它们长什么样', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  const panels = [
    { x: 28, title: 'ReLU', sub: 'f(x) = max(0, x)', color: C.blue, bg: C.blueBg, bd: C.blueBd, note: ['正数原样输出，负数直接归零', '7 → 7；−9 → 0', '常见于 CNN / MLP；便宜、快'] },
    { x: 334, title: 'GELU', sub: 'f(x) = x · Φ(x)', color: C.green, bg: C.greenBg, bd: C.greenBd, note: ['0 附近慢慢过渡，不是一刀切', '负数端输出与梯度趋近 0', 'Transformer 的默认激活'] },
    { x: 640, title: 'Softmax', sub: '分数 → 概率', color: C.purple, bg: C.purpleBg, bd: C.purpleBd, note: ['每个值先指数化，再除以总和', '[2, 1, 0] → [67%, 24%, 9%]', '用于多分类输出层'] },
  ];
  panels.forEach((p, idx) => {
    const w = 292, h = 350;
    parts.push(box(p.x, y0, w, h, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
    parts.push(box(p.x + 14, y0 + 14, 70, 28, { fill: p.color, stroke: p.color, rx: 14 }));
    parts.push(T(p.x + 49, y0 + 33, p.title, { fs: 14, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
    parts.push(T(p.x + 96, y0 + 34, p.sub, { fs: 13, w: 600, fill: SUB }));
    // 坐标轴
    const gx = p.x + 40, gy = y0 + 190, gw = 212, gh = 104;
    parts.push(`<line x1="${gx}" y1="${gy}" x2="${gx + gw}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
    parts.push(`<line x1="${gx}" y1="${gy - gh}" x2="${gx}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
    if (idx === 0) {
      parts.push(`<polyline points="${gx},${gy} ${gx + gw / 2},${gy} ${gx + gw},${gy - gh}" fill="none" stroke="${p.color}" stroke-width="4" stroke-linejoin="round"/>`);
      parts.push(T(gx + gw / 2 + 6, gy + 16, '0', { fs: 12, w: 600, fill: MUTE }));
      parts.push(T(gx + 8, gy - gh - 8, 'f(x)', { fs: 12, w: 600, fill: MUTE }));
    } else if (idx === 1) {
      const pts = [];
      for (let i = 0; i <= 24; i++) {
        const t = i / 24; const x = -3 + t * 6;
        const phi = 0.5 * (1 + Math.tanh(0.79788456 * (x + 0.044715 * x * x * x)));
        const fx = x * phi;
        const px = gx + (x + 3) / 6 * gw; const py = gy - (fx + 0.5) / 3.5 * gh;
        pts.push(`${px.toFixed(1)},${py.toFixed(1)}`);
      }
      parts.push(`<polyline points="${pts.join(' ')}" fill="none" stroke="${p.color}" stroke-width="4" stroke-linejoin="round"/>`);
      parts.push(T(gx + gw / 2 + 6, gy + 16, '0', { fs: 12, w: 600, fill: MUTE }));
    } else {
      const vals = [67, 24, 9]; const labels = ['第一类', '第二类', '第三类'];
      vals.forEach((v, i) => {
        const bh = Math.round((v / 67) * 84);
        const bx = gx + 26 + i * 60;
        parts.push(`<rect x="${bx}" y="${gy - bh}" width="40" height="${bh}" rx="8" fill="${p.color}" opacity="${i === 0 ? 1 : 0.55}"/>`);
        parts.push(T(bx + 20, gy - bh - 6, `${v}%`, { fs: 12.5, w: 700, fill: INK, anchor: 'middle' }));
        parts.push(T(bx + 20, gy + 17, labels[i], { fs: 11.5, w: 500, fill: SUB, anchor: 'middle' }));
      });
    }
    p.note.forEach((line, i) => parts.push(T(p.x + 22, y0 + 252 + i * 23, line, { fs: 13, w: i === 0 ? 700 : 500, fill: i === 0 ? INK : SUB })));
    parts.push(T(p.x + 22, y0 + 326, idx === 0 ? '开关：只放行正向推动' : idx === 1 ? '过渡：越靠近 0 打得越轻' : '分配：加起来等于 1', { fs: 12.5, w: 700, fill: p.color }));
  });
  const by = y0 + 370;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '记住：ReLU 看正负、GELU 看平滑、Softmax 看比例——它们都给网络带来“非线性”', { fs: 14.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 3. 反向传播 =================
save('ch02-backprop', build('2', '反向传播：前向算错多少，反向问每个参数该改多少', '梯度指的方向是“损失涨得最快”的上坡；要下山，就得朝反方向走——这就是更新公式里减号的来历', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 前向
  parts.push(box(28, y0, 904, 126, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(48, y0 + 30, '① 前向传播（从左往右）', { fs: 16, w: 800, fill: C.blue }));
  const fw = [['输入 x', '1 维'], ['层 1', '32 维'], ['层 2', '32 维'], ['预测 ŷ', '1 维'], ['损失 L', '错了多少']];
  fw.forEach(([a, b], i) => {
    const x = 64 + i * 172;
    parts.push(box(x, y0 + 48, 132, 56, { fill: '#FFFFFF', stroke: C.blueBd, rx: 12 }));
    parts.push(T(x + 66, y0 + 72, a, { fs: 15, w: 700, fill: INK, anchor: 'middle' }));
    parts.push(T(x + 66, y0 + 92, b, { fs: 12.5, w: 500, fill: SUB, anchor: 'middle' }));
    if (i < fw.length - 1) parts.push(arrow(x + 136, y0 + 76, x + 166, y0 + 76, { color: C.blue }));
  });
  // 反向
  const yb = y0 + 146;
  parts.push(box(28, yb, 904, 126, { fill: C.orangeBg, stroke: C.orangeBd }));
  parts.push(T(48, yb + 30, '② 反向传播（从右往左，数据形状始终对得上）', { fs: 16, w: 800, fill: '#B7631F' }));
  const bw = [['∂L/∂ŷ', '1 维'], ['∂L/∂层2', '32 维'], ['∂L/∂层1', '32 维'], ['∂L/∂W₁', '每个参数一份']];
  for (let i = 3; i >= 0; i--) {
    const x = 64 + i * 172 + 40;
    parts.push(box(x, yb + 48, 132, 56, { fill: '#FFFFFF', stroke: C.orangeBd, rx: 12 }));
    parts.push(T(x + 66, yb + 72, bw[i][0], { fs: 14.5, w: 700, fill: INK, anchor: 'middle' }));
    parts.push(T(x + 66, yb + 92, bw[i][1], { fs: 12.5, w: 500, fill: SUB, anchor: 'middle' }));
    if (i > 0) parts.push(arrow(x + 2, yb + 76, x - 34, yb + 76, { color: ORANGE, marker: 'arr-o' }));
  }
  // 中间解释：链式法则 / 减号
  const ym = yb + 146;
  parts.push(box(28, ym, 440, 136, { fill: '#FFFFFF', stroke: '#E1D9CA' }));
  parts.push(T(48, ym + 30, '链式法则：把沿途的倍数乘起来', { fs: 15.5, w: 800, fill: INK }));
  parts.push(T(48, ym + 58, 'b 动一点 → a 动多少 × a 动一点 → y 动多少', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(48, ym + 84, '每一层只说“我上游的梯度 × 我自己的导数”', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(48, ym + 112, 'PyTorch 的 backward() 就是照计算图倒着走一遍', { fs: 13, w: 700, fill: C.blue }));
  parts.push(box(492, ym, 440, 136, { fill: '#FFF9F2', stroke: C.orangeBd }));
  parts.push(T(512, ym + 30, '为什么公式里是减号？', { fs: 15.5, w: 800, fill: INK }));
  parts.push(T(512, ym + 58, '梯度 ∇L 指向上坡（损失涨最快）', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(512, ym + 84, '我们要下山 → 朝反方向走：W ← W − η·∇L', { fs: 14, w: 700, fill: '#B7631F' }));
  parts.push(T(512, ym + 112, 'η 是学习率：这一步迈多大', { fs: 13, w: 500, fill: SUB }));
  // 五步
  const y5 = ym + 156;
  parts.push(T(28, y5 + 18, '训练一轮的五件事（顺序不能换）：', { fs: 14.5, w: 800, fill: INK }));
  const steps = ['1 前向：算预测', '2 算损失 L', '3 zero_grad()', '4 backward()', '5 optimizer.step()'];
  let x = 28;
  steps.forEach((s, i) => {
    const c = chip(x, y5 + 30, s, { fs: 13.5, fill: i === 3 ? C.orangeBg : '#FFFFFF', stroke: i === 3 ? C.orangeBd : '#D9D2C3', h: 34 });
    parts.push(c.svg); x += c.w + 12;
    if (i < steps.length - 1) parts.push(T(x - 7, y5 + 52, '→', { fs: 14, w: 700, fill: MUTE, anchor: 'middle' }));
  });
  parts.push(T(28, y5 + 86, '第 3 步不能省：PyTorch 的梯度是累加的，不清零就会把上一轮的错也加上。', { fs: 13, w: 500, fill: SUB }));
  return { parts, bottom: y5 + 98 };
}));

// ================= 4. 损失函数 =================
save('ch02-loss', build('2', '损失函数：模型答得有多错，用一把尺子量出来', '连续值用均方误差（MSE），离散分类用交叉熵（Cross-Entropy）——任务不同，指挥棒也不同', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // MSE
  parts.push(box(28, y0, 440, 330, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(box(44, y0 + 16, 86, 28, { fill: C.blue, stroke: C.blue, rx: 14 }));
  parts.push(T(87, y0 + 35, 'MSE', { fs: 14, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(142, y0 + 36, '均方误差 · 回归任务', { fs: 14, w: 700, fill: INK }));
  parts.push(T(48, y0 + 72, 'L = 平均[(预测 − 真实)²]', { fs: 14, w: 600, fill: SUB }));
  // 散点 + 直线
  const gx = 60, gy = y0 + 270, gw = 370, gh = 150;
  parts.push(`<line x1="${gx}" y1="${gy}" x2="${gx + gw}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(`<line x1="${gx}" y1="${gy - gh}" x2="${gx}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(T(gx + 4, gy - gh - 6, '房价', { fs: 11.5, w: 600, fill: MUTE }));
  parts.push(T(gx + gw - 4, gy + 18, '面积 →', { fs: 11.5, w: 600, fill: MUTE, anchor: 'end' }));
  parts.push(`<line x1="${gx + 20}" y1="${gy - 30}" x2="${gx + gw - 20}" y2="${gy - gh + 22}" stroke="${C.blue}" stroke-width="3.5" stroke-linecap="round"/>`);
  const pts = [[90, 70], [150, 36], [210, 82], [260, 40], [310, 66], [350, 24]];
  pts.forEach(([dx, dy], i) => {
    const px = gx + dx, py = gy - dy;
    const lineY = gy - 30 - (dx - 20) * ((gh - 52) / (gw - 40));
    parts.push(`<line x1="${px}" y1="${py}" x2="${px}" y2="${lineY}" stroke="${ORANGE}" stroke-width="1.6" stroke-dasharray="4 3"/>`);
    parts.push(`<circle cx="${px}" cy="${py}" r="5" fill="${i === 3 ? ORANGE : C.blue}"/>`);
  });
  parts.push(T(48, y0 + 306, '误差平方后，大错被放大得更狠 → 模型倾向平滑预测', { fs: 13, w: 500, fill: SUB }));

  // 交叉熵
  const rx = 492, rw = 440;
  parts.push(box(rx, y0, rw, 330, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(box(rx + 16, y0 + 16, 86, 28, { fill: C.purple, stroke: C.purple, rx: 14 }));
  parts.push(T(rx + 59, y0 + 35, '交叉熵', { fs: 14, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(rx + 114, y0 + 36, '离散分类 · 看正确答案的概率', { fs: 14, w: 700, fill: INK }));
  parts.push(T(rx + 20, y0 + 72, 'L = −log(模型给正确答案的概率 p)', { fs: 14, w: 600, fill: SUB }));
  // 概率条
  const bars = [['猫（正确）', 0.99, C.green], ['狗', 0.008, '#C9D1DC'], ['鸟', 0.002, '#C9D1DC']];
  bars.forEach(([label, p, color], i) => {
    const y = y0 + 96 + i * 36;
    parts.push(T(rx + 22, y + 15, label, { fs: 13.5, w: 700, fill: INK }));
    parts.push(box(rx + 132, y + 1, 210, 18, { fill: '#EEF1F5', stroke: '#EEF1F5', rx: 9 }));
    parts.push(box(rx + 132, y + 1, Math.max(12, Math.round(p * 210)), 18, { fill: color, stroke: color, rx: 9 }));
    parts.push(T(rx + 354, y + 15, `${(p * 100).toFixed(1)}%`, { fs: 13, w: 700, fill: INK }));
  });
  // -log p 曲线
  const cx = rx + 46, cy = y0 + 306, cw = 156, ch = 78;
  parts.push(`<line x1="${cx}" y1="${cy}" x2="${cx + cw}" y2="${cy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(`<line x1="${cx}" y1="${cy - ch}" x2="${cx}" y2="${cy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  const cp = [];
  for (let i = 1; i <= 28; i++) {
    const p = 0.12 + (i / 28) * 0.86;
    const val = -Math.log(p);
    cp.push(`${(cx + (p - 0.1) / 0.9 * cw).toFixed(1)},${(cy - Math.min(1, val / 2.3) * ch).toFixed(1)}`);
  }
  parts.push(`<polyline points="${cp.join(' ')}" fill="none" stroke="${C.purple}" stroke-width="3.5" stroke-linejoin="round"/>`);
  parts.push(T(cx + 4, cy - ch - 8, '−log p：p 越小，惩罚涨得越快', { fs: 11.5, w: 600, fill: MUTE }));
  parts.push(T(cx + cw, cy + 16, 'p（正确答案）→', { fs: 11.5, w: 600, fill: MUTE, anchor: 'end' }));
  parts.push(T(rx + 226, y0 + 238, 'p = 0.99 → 损失 ≈ 0.01', { fs: 13, w: 700, fill: C.green }));
  parts.push(T(rx + 226, y0 + 264, 'p = 0.10 → 损失 ≈ 2.3', { fs: 13, w: 700, fill: '#B7631F' }));
  parts.push(T(rx + 226, y0 + 290, '逼模型给正确答案更高的概率', { fs: 12.5, w: 500, fill: SUB }));

  const by = y0 + 350;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '怎么选：预测连续的数（房价、温度）用 MSE；从几个类别里选一个（分词、猫狗鸟）用交叉熵', { fs: 14.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 5. 正则化 =================
save('ch02-regularization', build('2', '正则化：别把练习册答案背下来', '过拟合 = 训练集考 100 分、没见过的新题只考 60 分；Dropout 管结构，Weight Decay 管参数', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 左：过拟合曲线
  parts.push(box(28, y0, 340, 300, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(48, y0 + 32, '过拟合长什么样', { fs: 17, w: 800, fill: INK }));
  const gx = 56, gy = y0 + 240, gw = 280, gh = 160;
  parts.push(`<line x1="${gx}" y1="${gy}" x2="${gx + gw}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(`<line x1="${gx}" y1="${gy - gh}" x2="${gx}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(T(gx + 4, y0 + 72, '错误率', { fs: 11.5, w: 600, fill: MUTE }));
  parts.push(T(gx + gw, gy + 17, '训练时间 →', { fs: 11.5, w: 600, fill: MUTE, anchor: 'end' }));
  // 训练误差下降，测试误差先降后升
  parts.push(`<path d="M ${gx + 10} ${gy - gh + 30} C ${gx + 120} ${gy - gh + 70}, ${gx + 200} ${gy - 30}, ${gx + gw - 10} ${gy - 16}" fill="none" stroke="${C.blue}" stroke-width="3"/>`);
  parts.push(`<path d="M ${gx + 10} ${gy - gh + 36} C ${gx + 100} ${gy - gh + 80}, ${gx + 150} ${gy - 60}, ${gx + 210} ${gy - 56} C ${gx + 250} ${gy - 52}, ${gx + 270} ${gy - 86}, ${gx + gw - 10} ${gy - 110}" fill="none" stroke="${ORANGE}" stroke-width="3"/>`);
  parts.push(T(gx + gw - 6, gy - 118, '测试集', { fs: 12, w: 700, fill: ORANGE, anchor: 'end' }));
  parts.push(T(gx + gw - 6, gy - 6, '训练集', { fs: 12, w: 700, fill: C.blue, anchor: 'end' }));
  parts.push(T(48, y0 + 278, '背答案 → 新题就露馅', { fs: 13, w: 600, fill: SUB }));

  // 中：Dropout
  const mx = 384, mw = 268;
  parts.push(box(mx, y0, mw, 300, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(mx + 20, y0 + 32, 'Dropout：随机关掉神经元', { fs: 16, w: 800, fill: INK }));
  const layersD = [[mx + 44, [0, 1, 2]], [mx + 130, [0, 1, 2, 3]], [mx + 212, [0, 1]]];
  layersD.forEach(([lx, ys], li) => ys.forEach((yy) => {
    const cyD = y0 + 76 + yy * 44;
    const off = (li === 1 && yy === 1) || (li === 0 && yy === 2);
    parts.push(`<circle cx="${lx}" cy="${cyD}" r="13" fill="${off ? '#F1F1F1' : C.greenBg}" stroke="${off ? '#C9D1DC' : C.green}" stroke-width="1.8"/>`);
    if (off) {
      parts.push(`<line x1="${lx - 7}" y1="${cyD - 7}" x2="${lx + 7}" y2="${cyD + 7}" stroke="#D98A8A" stroke-width="2.2"/>`);
      parts.push(`<line x1="${lx + 7}" y1="${cyD - 7}" x2="${lx - 7}" y2="${cyD + 7}" stroke="#D98A8A" stroke-width="2.2"/>`);
    }
  }));
  parts.push(T(mx + 20, y0 + 244, '训练时每个神经元以概率 p 被关掉', { fs: 13, w: 600, fill: SUB }));
  parts.push(T(mx + 20, y0 + 266, '强迫模型不依赖任何单个神经元', { fs: 13, w: 600, fill: SUB }));
  parts.push(T(mx + 20, y0 + 288, '测试时全开（并做反向缩放）', { fs: 13, w: 700, fill: C.green }));

  // 右：Weight Decay
  const rx = 668, rw = 264;
  parts.push(box(rx, y0, rw, 300, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(rx + 20, y0 + 32, 'Weight Decay：把权重往 0 拉', { fs: 16, w: 800, fill: INK }));
  // 权重条被拉向 0
  const rows = [['w₁', 0.92], ['w₂', 1.0], ['w₃', 0.8]];
  rows.forEach(([label, v], i) => {
    const yy = y0 + 70 + i * 54;
    parts.push(T(rx + 24, yy + 16, label, { fs: 13.5, w: 700, fill: INK }));
    parts.push(box(rx + 56, yy + 2, 160, 20, { fill: '#EEF1F5', stroke: '#EEF1F5', rx: 10 }));
    parts.push(box(rx + 56, yy + 2, Math.round(v * 160), 20, { fill: C.blueBg, stroke: C.blueD || '#7DA4C8', rx: 10 }));
    parts.push(T(rx + 246, yy + 17, '→ 0', { fs: 12.5, w: 700, fill: '#B7631F', anchor: 'end' }));
  });
  parts.push(T(rx + 20, y0 + 230, '损失里加一项 λ‖W‖²', { fs: 13.5, w: 700, fill: INK }));
  parts.push(T(rx + 20, y0 + 254, '每走一步，权重都向 0 缩一点', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 278, '参数小 → 规律简单、更平滑', { fs: 12.5, w: 500, fill: SUB }));

  const by = y0 + 320;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '一句话：Dropout 管结构（谁参与），Weight Decay 管参数（别太大）——都是为了防止死记硬背', { fs: 14.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 6. 归一化 =================
save('ch02-normalization', build('2', '归一化：每一层都配一把尺子', '把激活值拉回“平均 0、大小适中”：BatchNorm 按列算（跨样本），LayerNorm 按行算（同一样本）', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 左侧 2x3 表格
  parts.push(box(28, y0, 390, 330, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(48, y0 + 32, '一张 2 行 × 3 列的小表', { fs: 17, w: 800, fill: INK }));
  parts.push(T(48, y0 + 56, '每个格子是一个激活值（2 个样本 × 3 个特征）', { fs: 13, w: 500, fill: SUB }));
  const tx = 78, ty = y0 + 84, cw = 92, rh = 56;
  const headers = ['特征1', '特征2', '特征3'];
  headers.forEach((h, c) => parts.push(T(tx + c * cw + 35, ty - 6, h, { fs: 12.5, w: 700, fill: SUB, anchor: 'middle' })));
  const vals = [[1, 2, 3], [4, 5, 6]];
  vals.forEach((row, r) => {
    parts.push(T(tx - 8, ty + 34 + r * rh, r === 0 ? '样本甲' : '样本乙', { fs: 13, w: 700, fill: INK, anchor: 'end' }));
    row.forEach((v, c) => {
      const x = tx + c * cw, y = ty + 10 + r * rh;
      parts.push(box(x, y, 70, 38, { fill: '#F7F3EA', stroke: '#E1D9CA', rx: 9 }));
      parts.push(T(x + 35, y + 25, v.toFixed(1), { fs: 15, w: 700, fill: INK, anchor: 'middle' }));
    });
  });
  // BN 列框 (特征1 竖框)
  parts.push(`<rect x="${tx - 8}" y="${ty + 4}" width="86" height="116" rx="12" fill="none" stroke="${C.blue}" stroke-width="2.5" stroke-dasharray="6 4"/>`);
  parts.push(T(tx + 35, ty + 146, 'BatchNorm 按列：', { fs: 13, w: 700, fill: C.blue, anchor: 'middle' }));
  parts.push(T(tx + 35, ty + 166, '(1+4)/2 = 2.5', { fs: 12.5, w: 600, fill: SUB, anchor: 'middle' }));
  // LN 行框 (样本甲)
  parts.push(`<rect x="${tx - 6}" y="${ty + 4}" width="266" height="58" rx="12" fill="none" stroke="${C.green}" stroke-width="2.5" stroke-dasharray="6 4"/>`);
  parts.push(T(tx + 114, ty + 200, 'LayerNorm 按行：对样本甲自己的 3 个特征算', { fs: 12.5, w: 700, fill: C.green, anchor: 'middle' }));
  parts.push(T(tx + 114, ty + 221, '(1+2+3)/3 = 2', { fs: 12.5, w: 600, fill: SUB, anchor: 'middle' }));

  // 右侧对比卡
  const rx = 442, rw = 490;
  parts.push(box(rx, y0, rw, 150, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(rx + 20, y0 + 30, 'BatchNorm（批归一化）', { fs: 16, w: 800, fill: C.blue }));
  parts.push(T(rx + 20, y0 + 56, '按列算：同一个特征，跨一批样本求均值/方差', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 82, '优点：允许更大学习率，对初始化不敏感', { fs: 13, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 108, '短板：依赖 batch 大小 → CNN 时代常用', { fs: 13, w: 600, fill: '#1F4E79' }));

  parts.push(box(rx, y0 + 166, rw, 164, { fill: C.greenBg, stroke: C.greenBd }));
  parts.push(T(rx + 20, y0 + 196, 'LayerNorm（层归一化）', { fs: 16, w: 800, fill: C.green }));
  parts.push(T(rx + 20, y0 + 222, '按行算：一个样本自己的所有特征求均值/方差', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 248, '优点：不依赖 batch 大小，适合序列模型', { fs: 13, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 274, 'Transformer 的标配（或用简化版 RMSNorm）', { fs: 13, w: 600, fill: '#1E5B43' }));
  parts.push(T(rx + 20, y0 + 306, 'pre-norm：先归一化再进子层（现代 LLM 默认）；post-norm：先算子层再归一化', { fs: 12, w: 500, fill: SUB }));

  const by = y0 + 350;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '记法：BN 比“列”（跨样本），LN 比“行”（同一样本）；归一化后还要乘 γ、加 β 让模型自己微调', { fs: 14, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 7. 分词器 =================
save('ch04-tokenizer', build('4', '分词器：模型只认编号，先把文字切成 token', '按字、按词、按子词三种切法；子词方案最实用——新词一个都不认识，也能拆成已有碎块拼出来', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  const cards = [
    { title: '按字切', color: C.blue, bg: C.blueBg, bd: C.blueBd, ex: ['深', '度', '学', '习'], pro: '词表小；但序列长、语义碎' },
    { title: '按词切', color: C.purple, bg: C.purpleBg, bd: C.purpleBd, ex: ['深度', '学习'], pro: '短而完整；但新词直接不认识' },
    { title: '按子词切（常用）', color: C.green, bg: C.greenBg, bd: C.greenBd, ex: ['深度', '学习', '很', '有趣'], pro: '常用词整个收，生僻词拆碎块' },
  ];
  cards.forEach((c, i) => {
    const x = 28 + i * 308, w = 288;
    parts.push(box(x, y0, w, 188, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
    parts.push(box(x + 14, y0 + 14, 132, 28, { fill: c.color, stroke: c.color, rx: 14 }));
    parts.push(T(x + 80, y0 + 33, c.title, { fs: 13.5, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
    let cx = x + 18;
    c.ex.forEach((t) => { const ch = chip(cx, y0 + 58, t, { fs: 14, fill: c.bg, stroke: c.bd, color: INK, h: 32 }); parts.push(ch.svg); cx += ch.w + 8; });
    parts.push(T(x + 18, y0 + 124, c.pro, { fs: 13, w: 500, fill: SUB }));
    parts.push(T(x + 18, y0 + 152, i === 2 ? '词表几万到十几万块' : i === 0 ? '最细的粒度' : '词表会爆炸', { fs: 12.5, w: 700, fill: c.color }));
  });
  // 子词拆词示意
  const y1 = y0 + 208;
  parts.push(box(28, y1, 904, 150, { fill: C.greenBg, stroke: C.greenBd }));
  parts.push(T(48, y1 + 32, '“新词一个都不认识”时，子词怎么救场', { fs: 16.5, w: 800, fill: INK }));
  const seq = [['ChatGPT', '#FFFFFF', '#D9D2C3'], ['→', null], ['Chat', C.greenBg, C.green], ['+', null], ['G', C.greenBg, C.green], ['+', null], ['PT', C.greenBg, C.green]];
  let sx = 60;
  seq.forEach(([t, fill, stroke]) => {
    if (!fill) { parts.push(T(sx, y1 + 82, t, { fs: 18, w: 700, fill: MUTE })); sx += 30; return; }
    const ch = chip(sx, y1 + 58, t, { fs: 15.5, fill, stroke, color: INK, h: 36 });
    parts.push(ch.svg); sx += ch.w + 10;
  });
  parts.push(T(60, y1 + 126, '“Chat”“G”“PT”都是词表里已有的碎块 → 拼起来就能表示从没见过的新词。', { fs: 13.5, w: 600, fill: SUB }));

  // 文字 → token → 编号
  const y2 = y1 + 170;
  parts.push(box(28, y2, 904, 94, { fill: '#FFFFFF', stroke: '#E1D9CA' }));
  parts.push(T(48, y2 + 28, '模型看到的是这样一串编号：', { fs: 14, w: 800, fill: INK }));
  const toks = [['“Hello”', '15496'], ['“ world”', '995'], ['“!”', '0']];
  let tx2 = 48;
  toks.forEach(([t, id]) => {
    parts.push(box(tx2, y2 + 42, 150, 38, { fill: C.blueBg, stroke: C.blueBd, rx: 10 }));
    parts.push(T(tx2 + 75, y2 + 60, t, { fs: 14, w: 700, fill: INK, anchor: 'middle' }));
    parts.push(T(tx2 + 75, y2 + 75, `编号 ${id}`, { fs: 11.5, w: 600, fill: C.blue, anchor: 'middle' }));
    parts.push(T(tx2 + 160, y2 + 67, '→', { fs: 15, w: 700, fill: MUTE, anchor: 'middle' }));
    tx2 += 176;
  });
  parts.push(T(tx2 + 10, y2 + 66, '…… 模型内部只认这些整数，不认文字', { fs: 14, w: 700, fill: C.blue }));
  return { parts, bottom: y2 + 94 };
}));

// ================= 8. BPE =================
save('ch04-bpe', build('4', 'BPE：从最常见的相邻“碎块”开始合并', '先把文字切成最小单位，再反复统计“哪两个相邻符号挨得最多”焊成一个新块；字节级 BPE 连中文也不怕', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  parts.push(box(28, y0, 580, 392, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(48, y0 + 32, '一个迷你 BPE 的合并过程（语料：low lower lowest）', { fs: 16.5, w: 800, fill: INK }));
  const stages = [
    { label: '第 0 步：先切成最小单位', tokens: ['l', 'o', 'w', 'l', 'o', 'w', 'e', 'r'], note: '此时词表里只有单个字符' },
    { label: '第 1 次合并：l + o 挨得最多 → 焊成 lo', tokens: ['lo', 'w', 'lo', 'w', 'e', 'r'], note: '词表新增一块 “lo”' },
    { label: '第 2 次合并：lo + w 最多 → 焊成 low', tokens: ['low', 'low', 'e', 'r'], note: '词表新增一块 “low”' },
    { label: '第 3 次合并：e + r 最多 → 焊成 er', tokens: ['low', 'low', 'er'], note: '继续到词表够大为止' },
  ];
  let sy = y0 + 58;
  stages.forEach((st, i) => {
    parts.push(T(48, sy + 18, st.label, { fs: 13.5, w: 700, fill: i === 0 ? INK : C.orange }));
    let sx = 48;
    st.tokens.forEach((t, k) => {
      const hl = (i === 1 && (t === 'lo')) || (i === 2 && t === 'low') || (i === 3 && t === 'er');
      const c = chip(sx, sy + 27, t, { fs: 14, fill: hl ? C.orangeBg : C.blueBg, stroke: hl ? C.orangeBd : C.blueBd, h: 30 });
      parts.push(c.svg); sx += c.w + 7;
    });
    parts.push(T(48, sy + 73, st.note, { fs: 12, w: 500, fill: SUB }));
    sy += 80;
  });
  // 右：字节级 / SentencePiece
  const rx = 628, rw = 304;
  parts.push(box(rx, y0, rw, 156, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(rx + 18, y0 + 28, '字节级 BPE', { fs: 15.5, w: 800, fill: C.blue }));
  parts.push(T(rx + 18, y0 + 52, '先按 UTF-8 字节切开（1 个汉字 ≈ 3 字节），', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 18, y0 + 72, '再在字节上合并。空格不再重要，', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 18, y0 + 92, '中文、日文、表情符号都能处理。', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 18, y0 + 124, '许多现代 LLM 采用它', { fs: 12.5, w: 700, fill: C.blue }));

  parts.push(box(rx, y0 + 176, rw, 144, { fill: C.purpleBg, stroke: C.purpleBd }));
  parts.push(T(rx + 18, y0 + 204, 'SentencePiece', { fs: 15.5, w: 800, fill: C.purple }));
  parts.push(T(rx + 18, y0 + 228, '不把空格当回事：整句直接当字符流处理', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 18, y0 + 248, '内部跑 Unigram 或 BPE 两种算法之一', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 18, y0 + 268, '天生适合中文、日文这类没空格的语言', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(rx + 18, y0 + 298, '多语言模型常用', { fs: 12.5, w: 700, fill: C.purple }));

  const by = y0 + 414;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '对比：WordPiece 也合并，但挑“让语料概率涨最多”的那一对；BPE 挑“出现最多”的那一对', { fs: 14, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 9. 缩放定律 =================
save('ch04-scaling-law', build('4', '缩放定律：模型、数据、算力要一起放大', '参数每翻 10 倍，损失按固定比例下降；但模型和数据要匹配——大约 1 个参数配 20 个训练 token', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 左：log-log 曲线
  parts.push(box(28, y0, 430, 324, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(48, y0 + 32, '幂律：在双对数坐标上是一条直线', { fs: 16, w: 800, fill: INK }));
  const gx = 66, gy = y0 + 274, gw = 356, gh = 196;
  parts.push(`<line x1="${gx}" y1="${gy}" x2="${gx + gw}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(`<line x1="${gx}" y1="${gy - gh}" x2="${gx}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(T(gx + 4, y0 + 54, '损失', { fs: 12, w: 600, fill: MUTE }));
  parts.push(T(gx + gw, gy + 19, '参数量 / 数据量 / 算力 →', { fs: 12, w: 600, fill: MUTE, anchor: 'end' }));
  parts.push(`<line x1="${gx + 26}" y1="${gy - gh + 34}" x2="${gx + gw - 24}" y2="${gy - 36}" stroke="${C.blue}" stroke-width="4" stroke-linecap="round"/>`);
  for (let i = 0; i < 4; i++) {
    const t = (i + 0.5) / 4;
    const px = gx + 26 + t * (gw - 50), py = gy - gh + 34 + t * (gh - 70);
    parts.push(`<circle cx="${px}" cy="${py}" r="5" fill="${C.blue}"/>`);
  }
  parts.push(T(gx + 36, gy - gh + 68, '每变大 10 倍，损失降一个固定比例', { fs: 13.5, w: 700, fill: C.blue }));
  parts.push(T(gx + 36, gy - gh + 92, '三个维度形状相似——“大力出奇迹”', { fs: 12.5, w: 500, fill: SUB }));

  // 右：1:20 配比对比
  const rx = 482, rw = 450;
  parts.push(box(rx, y0, rw, 324, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(rx + 22, y0 + 32, '同样算力下：模型和数据要匹配', { fs: 16.5, w: 800, fill: INK }));
  const rows = [
    { name: '旧想法（Kaplan）', params: '175B', tokens: '300B', ratio: '1 : 1.7', note: '每个参数只吃到 1.7 个 token，数据喂不饱', color: '#D98A8A' },
    { name: '修正配置（Chinchilla）', params: '70B', tokens: '1.4T', ratio: '1 : 20', note: '参数少四成，反而多数任务更强', color: C.green },
  ];
  rows.forEach((r, i) => {
    const y = y0 + 56 + i * 116;
    parts.push(box(rx + 18, y, rw - 36, 100, { fill: '#FFFFFF', stroke: '#D9D2C3', rx: 12 }));
    parts.push(T(rx + 34, y + 26, r.name, { fs: 13.5, w: 800, fill: r.color }));
    parts.push(T(rx + 34, y + 52, `参数 ${r.params} · token ${r.tokens}`, { fs: 13.5, w: 700, fill: INK }));
    parts.push(T(rx + rw - 34, y + 52, `参数 : token = ${r.ratio}`, { fs: 13.5, w: 800, fill: r.color, anchor: 'end' }));
    parts.push(T(rx + 34, y + 78, r.note, { fs: 12.5, w: 500, fill: SUB }));
  });
  parts.push(T(rx + 22, y0 + 298, '现代还会“故意过度训练”：小模型 + 多数据，省推理成本', { fs: 12.5, w: 700, fill: C.blue }));

  const by = y0 + 344;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '记住：模型变大、数据也要跟着变多；光把模型做大而数据跟不上，是白花钱', { fs: 14.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 10. SFT =================
save('ch04-sft', build('4', 'SFT 监督微调：把“会接话”的模型教成“会听话”', '预训练教模型猜下一个 token；SFT 用 (指令, 回答) 对继续训练，让它学会按指令办事', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 左：Base vs SFT
  parts.push(box(28, y0, 440, 178, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(box(44, y0 + 16, 78, 28, { fill: '#8C9AAE', stroke: '#8C9AAE', rx: 14 }));
  parts.push(T(83, y0 + 35, 'Base 模型', { fs: 13, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(140, y0 + 36, '只会接着往下说', { fs: 14, w: 700, fill: INK }));
  parts.push(box(48, y0 + 62, 400, 44, { fill: '#F6F7F9', stroke: '#E1D9CA', rx: 10 }));
  parts.push(T(64, y0 + 89, '问：中国的首都是哪里？', { fs: 13.5, w: 600, fill: INK }));
  parts.push(T(64, y0 + 128, 'Base 可能接：“中国的首都是哪里？这是一个常见问题……”', { fs: 13, w: 500, fill: '#B7631F' }));
  parts.push(T(64, y0 + 152, '（把问题续写下去，而不是回答）', { fs: 12, w: 500, fill: SUB }));

  parts.push(box(28, y0 + 196, 440, 178, { fill: C.greenBg, stroke: C.greenBd }));
  parts.push(box(44, y0 + 212, 78, 28, { fill: C.green, stroke: C.green, rx: 14 }));
  parts.push(T(83, y0 + 231, 'SFT 后', { fs: 13, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(140, y0 + 232, '按指令给回答', { fs: 14, w: 700, fill: INK }));
  parts.push(box(48, y0 + 258, 400, 44, { fill: '#FFFFFF', stroke: C.greenBd, rx: 10 }));
  parts.push(T(64, y0 + 285, '问：中国的首都是哪里？', { fs: 13.5, w: 600, fill: INK }));
  parts.push(T(64, y0 + 324, '答：北京。', { fs: 13.5, w: 700, fill: C.green }));
  parts.push(T(64, y0 + 350, '学会了“看到指令 → 给出回答”', { fs: 12.5, w: 500, fill: SUB }));

  // 右：数据形态
  const rx = 492, rw = 440;
  parts.push(box(rx, y0, rw, 374, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(rx + 20, y0 + 32, '训练数据：一条一条的 (指令, 回答) 对', { fs: 16, w: 800, fill: INK }));
  const pairs = [['把这句话翻成英文：今天天气很好', 'The weather is nice today.'], ['用一句话解释什么是 Agent', '能自己看情况、动手把事办完的程序。']];
  pairs.forEach(([q, a], i) => {
    const y = y0 + 54 + i * 92;
    parts.push(box(rx + 20, y, rw - 40, 76, { fill: i === 0 ? C.blueBg : C.purpleBg, stroke: i === 0 ? C.blueBd : C.purpleBd, rx: 12 }));
    parts.push(T(rx + 36, y + 26, '指令：' + q, { fs: 12.5, w: 600, fill: INK }));
    parts.push(T(rx + 36, y + 52, '回答：' + a, { fs: 12.5, w: 600, fill: C.green }));
  });
  parts.push(T(rx + 20, y0 + 256, '数据从哪来？', { fs: 14, w: 800, fill: INK }));
  const srcs = ['人工标注（质量高、贵）', '强模型蒸馏（老师带学生）', '用户日志里筛高质量对话', '规则 / 模板合成'];
  srcs.forEach((s, i) => {
    const c = chip(rx + 20, y0 + 270 + i * 26, s, { fs: 12, fill: '#F7F3EA', stroke: '#E1D9CA', h: 22, padX: 8, bold: 500, color: SUB });
    parts.push(c.svg);
  });
  parts.push(T(rx + rw - 20, y0 + 350, '多样化比数量更重要', { fs: 12.5, w: 700, fill: C.blue, anchor: 'end' }));

  const by = y0 + 394;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '一句话：预训练让它“会续写”，SFT 用问答对教它“听指令回答”', { fs: 14.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 11. LoRA =================
save('ch04-lora', build('4', 'LoRA：冻结主权重，只训练两条小旁路', '把大矩阵 ΔW 拆成两个很窄的矩阵 B × A；参数量从 16M 降到约 65K（0.4%），推理时还能合回去', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  parts.push(box(28, y0, 904, 250, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(48, y0 + 32, '输入 x 同时走两条路', { fs: 16.5, w: 800, fill: INK }));
  // 输入
  parts.push(box(48, y0 + 104, 110, 48, { fill: C.blueBg, stroke: C.blueBd, rx: 12 }));
  parts.push(T(103, y0 + 134, '输入 x', { fs: 15, w: 700, fill: INK, anchor: 'middle' }));
  // 上线：冻结 W
  parts.push(`<path d="M 158 ${y0 + 120} C 210 ${y0 + 120}, 210 ${y0 + 78}, 270 ${y0 + 78}" fill="none" stroke="${C.blue}" stroke-width="2.5" marker-end="url(#arr)"/>`);
  parts.push(box(272, y0 + 46, 300, 62, { fill: C.blueBg, stroke: C.blue, rx: 12, sw: 1.8 }));
  parts.push(T(422, y0 + 72, '原始权重 W（4096 × 4096）', { fs: 15, w: 800, fill: C.blue, anchor: 'middle' }));
  parts.push(T(422, y0 + 94, '冻结 ❄ 不训练 · 约 16M 参数', { fs: 12.5, w: 600, fill: SUB, anchor: 'middle' }));
  // 下线：A → B
  parts.push(`<path d="M 158 ${y0 + 138} C 210 ${y0 + 138}, 210 ${y0 + 178}, 270 ${y0 + 178}" fill="none" stroke="${ORANGE}" stroke-width="2.5" marker-end="url(#arr-o)"/>`);
  parts.push(box(272, y0 + 146, 128, 62, { fill: C.orangeBg, stroke: C.orangeBd, rx: 12, sw: 1.8 }));
  parts.push(T(336, y0 + 172, 'A（8 × 4096）', { fs: 13.5, w: 800, fill: '#B7631F', anchor: 'middle' }));
  parts.push(T(336, y0 + 193, '训练 ✎', { fs: 12.5, w: 600, fill: SUB, anchor: 'middle' }));
  parts.push(arrow(404, y0 + 177, 446, y0 + 177, { color: ORANGE, marker: 'arr-o' }));
  parts.push(box(448, y0 + 146, 128, 62, { fill: C.orangeBg, stroke: C.orangeBd, rx: 12, sw: 1.8 }));
  parts.push(T(512, y0 + 172, 'B（4096 × 8）', { fs: 13.5, w: 800, fill: '#B7631F', anchor: 'middle' }));
  parts.push(T(512, y0 + 193, '训练 ✎', { fs: 12.5, w: 600, fill: SUB, anchor: 'middle' }));
  // 加和
  parts.push(`<path d="M 572 ${y0 + 78} H 660 V ${y0 + 120}" fill="none" stroke="${C.blue}" stroke-width="2.5"/>`);
  parts.push(`<path d="M 576 ${y0 + 177} H 660 V ${y0 + 146}" fill="none" stroke="${ORANGE}" stroke-width="2.5"/>`);
  parts.push(`<circle cx="660" cy="${y0 + 133}" r="22" fill="#FFFFFF" stroke="${INK}" stroke-width="2"/>`);
  parts.push(T(660, y0 + 140, '+', { fs: 24, w: 800, fill: INK, anchor: 'middle' }));
  parts.push(arrow(682, y0 + 133, 740, y0 + 133, {}));
  parts.push(box(744, y0 + 108, 160, 50, { fill: C.greenBg, stroke: C.greenBd, rx: 12 }));
  parts.push(T(824, y0 + 132, '输出 = Wx + BAx', { fs: 13.5, w: 800, fill: C.green, anchor: 'middle' }));
  parts.push(T(824, y0 + 150, '推理时可合并回 W', { fs: 11.5, w: 500, fill: SUB, anchor: 'middle' }));
  parts.push(T(48, y0 + 232, 'B 初始化为 0 → 训练刚开始 BA = 0，模型行为与原模型完全一样；再慢慢学出改动', { fs: 13, w: 600, fill: SUB }));

  // 底部数字 + QLoRA
  const y1 = y0 + 270;
  parts.push(box(28, y1, 440, 128, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(48, y1 + 30, '算一笔账：参数少了多少', { fs: 15.5, w: 800, fill: INK }));
  parts.push(T(48, y1 + 58, '原始 W：4096 × 4096 = 16,777,216（约 16M）', { fs: 13.5, w: 600, fill: SUB }));
  parts.push(T(48, y1 + 84, 'LoRA 新增：4096×8 + 8×4096 = 65,536（约 65K）', { fs: 13.5, w: 700, fill: C.blue }));
  parts.push(T(48, y1 + 110, '占比约 0.4% —— 只动了一小碟“酱料”', { fs: 13, w: 600, fill: SUB }));
  parts.push(box(492, y1, 440, 128, { fill: C.purpleBg, stroke: C.purpleBd }));
  parts.push(T(512, y1 + 30, 'QLoRA：再把主权重压到 4-bit', { fs: 15.5, w: 800, fill: C.purple }));
  parts.push(T(512, y1 + 58, 'fp16 每个参数 2 字节 → 4-bit 只占半个字节', { fs: 13.5, w: 600, fill: SUB }));
  parts.push(T(512, y1 + 84, '显存降到约 1/4，再在量化后的 base 上做 LoRA', { fs: 13.5, w: 600, fill: SUB }));
  parts.push(T(512, y1 + 110, '例子：单张 48GB 卡微调 65B 模型', { fs: 13, w: 700, fill: C.purple }));
  return { parts, bottom: y1 + 128 };
}));

// ================= 12. 灾难性遗忘 =================
save('ch04-forgetting', build('4', '灾难性遗忘：学新东西时别把旧本事忘了', '同一套参数既装旧知识又装新技能；SFT 全是新指令时容易“擦掉”旧能力，掺一部分预训练语料就能复习', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // 两条曲线对比
  parts.push(box(28, y0, 460, 310, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
  parts.push(T(48, y0 + 32, '旧能力保留得怎么样', { fs: 16.5, w: 800, fill: INK }));
  const gx = 64, gy = y0 + 264, gw = 388, gh = 186;
  parts.push(`<line x1="${gx}" y1="${gy}" x2="${gx + gw}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(`<line x1="${gx}" y1="${gy - gh}" x2="${gx}" y2="${gy}" stroke="#C9D1DC" stroke-width="1.5"/>`);
  parts.push(T(gx + 4, y0 + 56, '旧能力得分', { fs: 12, w: 600, fill: MUTE }));
  parts.push(T(gx + gw, gy + 18, 'SFT 步数 →', { fs: 12, w: 600, fill: MUTE, anchor: 'end' }));
  parts.push(`<path d="M ${gx + 10} ${gy - gh + 28} C ${gx + 110} ${gy - gh + 40}, ${gx + 180} ${gy - 110}, ${gx + gw - 10} ${gy - 34}" fill="none" stroke="#D98A8A" stroke-width="3.5"/>`);
  parts.push(`<path d="M ${gx + 10} ${gy - gh + 28} C ${gx + 130} ${gy - gh + 34}, ${gx + 220} ${gy - gh + 52}, ${gx + gw - 10} ${gy - gh + 62}" fill="none" stroke="${C.green}" stroke-width="3.5"/>`);
  parts.push(T(gx + gw - 12, gy - 44, 'SFT 100% 新数据', { fs: 12.5, w: 700, fill: '#D98A8A', anchor: 'end' }));
  parts.push(T(gx + gw - 12, gy - gh + 54, 'SFT 70–90% + 预训练 10–30%', { fs: 12.5, w: 700, fill: C.green, anchor: 'end' }));
  parts.push(T(48, y0 + 292, '掺一点预训练语料 = 学新同时“复习旧”', { fs: 13, w: 600, fill: SUB }));

  // 右侧说明
  const rx = 508, rw = 424;
  parts.push(box(rx, y0, rw, 310, { fill: C.orangeBg, stroke: C.orangeBd }));
  parts.push(T(rx + 20, y0 + 32, '为什么会忘？', { fs: 16.5, w: 800, fill: INK }));
  parts.push(T(rx + 20, y0 + 60, '神经网络用同一套参数“装”所有能力。', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 84, '学新任务时梯度更新参数，', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 108, '不可避免地会擦掉一部分旧知识。', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(rx + 20, y0 + 146, '四种常用缓解策略', { fs: 15, w: 800, fill: '#B7631F' }));
  const tips = [['低学习率 + 少轮数', '1e-5 级别，跑 2–3 轮，参数改动小'], ['与预训练数据混训', '掺 10–30% 旧语料，边学边复习'], ['正则化（EWC）', '给旧任务的重要参数加约束'], ['用 LoRA', '只更新一小撮参数，扰动小']];
  tips.forEach(([t, d], i) => {
    const y = y0 + 166 + i * 34;
    parts.push(`<circle cx="${rx + 26}" cy="${y + 10}" r="4" fill="${ORANGE}"/>`);
    parts.push(T(rx + 38, y + 15, t, { fs: 13, w: 700, fill: INK }));
    parts.push(T(rx + 168, y + 15, d, { fs: 12, w: 500, fill: SUB }));
  });
  const by = y0 + 330;
  parts.push(box(28, by, 904, 44, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 28, '一句话：学新不忘旧——混一点预训练数据、用低学习率、或少动参数（LoRA）', { fs: 14.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 44 };
}));

// ================= 13. DPO vs PPO =================
save('ch05-dpo', build('5', 'DPO：不请老师，用偏好对直接对比', 'PPO 要先训练奖励模型，再用强化学习调策略；DPO 拿同一批偏好对 (A 好, B 差)，直接改语言模型的参数', (head) => {
  const y0 = head.bottom + 16;
  const parts = [];
  // PPO 路线
  parts.push(box(28, y0, 904, 120, { fill: C.blueBg, stroke: C.blueBd }));
  parts.push(T(48, y0 + 30, 'RLHF / PPO：三步走', { fs: 16, w: 800, fill: C.blue }));
  const ppo = ['SFT 模型', '人类偏好标注\n两两比较', '训练奖励模型\n学会打分', 'PPO 强化学习\n再调策略'];
  ppo.forEach((t, i) => {
    const x = 48 + i * 218;
    parts.push(box(x, y0 + 46, 176, 56, { fill: '#FFFFFF', stroke: C.blueBd, rx: 12 }));
    const lines = t.split('\n');
    lines.forEach((l, k) => parts.push(T(x + 88, y0 + 68 + k * 18, l, { fs: 12.5, w: k === 0 ? 700 : 500, fill: k === 0 ? INK : SUB, anchor: 'middle' })));
    if (i < 3) parts.push(arrow(x + 180, y0 + 74, x + 212, y0 + 74, { color: C.blue }));
  });
  // DPO 路线
  const y1 = y0 + 136;
  parts.push(box(28, y1, 904, 120, { fill: C.greenBg, stroke: C.greenBd }));
  parts.push(T(48, y1 + 30, 'DPO：两步走（省掉奖励模型和强化学习）', { fs: 16, w: 800, fill: C.green }));
  const dpo = ['SFT 模型', '同一批偏好对\n(A 更好, B 更差)', '直接优化语言模型\n参数朝偏好对更新'];
  dpo.forEach((t, i) => {
    const x = 48 + i * 288;
    parts.push(box(x, y1 + 46, 236, 56, { fill: '#FFFFFF', stroke: C.greenBd, rx: 12 }));
    const lines = t.split('\n');
    lines.forEach((l, k) => parts.push(T(x + 118, y1 + 68 + k * 18, l, { fs: 12.5, w: k === 0 ? 700 : 500, fill: k === 0 ? INK : SUB, anchor: 'middle' })));
    if (i < 2) parts.push(arrow(x + 240, y1 + 74, x + 282, y1 + 74, { color: C.green }));
  });
  // 说明卡
  const y2 = y1 + 136;
  parts.push(box(28, y2, 440, 136, { fill: '#FFFFFF', stroke: '#E1D9CA' }));
  parts.push(T(48, y2 + 30, '同一个问题：A 比 B 好，怎么利用？', { fs: 15, w: 800, fill: INK }));
  parts.push(T(48, y2 + 58, 'PPO：让奖励模型分别给 A、B 打分，', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(48, y2 + 82, '再用分数去训练策略模型（要 4 个模型配合）。', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(48, y2 + 112, '类比：请老师先学会打分，再教学生。', { fs: 13, w: 700, fill: C.blue }));
  parts.push(box(492, y2, 440, 136, { fill: '#FFFFFF', stroke: '#E1D9CA' }));
  parts.push(T(512, y2 + 30, 'DPO 的巧妙之处', { fs: 15, w: 800, fill: INK }));
  parts.push(T(512, y2 + 58, '不单独训练奖励模型：偏好对直接变成损失，', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(512, y2 + 82, '让模型提高 A 的概率、降低 B 的概率。', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(T(512, y2 + 112, '类比：不请老师，只做考卷对照。', { fs: 13, w: 700, fill: C.green }));
  parts.push(T(48, y2 + 160, '配套数据与推导见 5.5；损失：L = −log σ(β·[log π(A)/π_ref(A) − log π(B)/π_ref(B)])', { fs: 12.5, w: 500, fill: SUB }));
  return { parts, bottom: y2 + 176 };
}));
// ================= 14. Ch1：AI ⊃ ML ⊃ DL =================
save('ch01-ai-ml-dl', build('1', 'AI ⊃ ML ⊃ DL：三个概念是层层包含的关系', 'AI 是目标，机器学习（ML）是实现方法，深度学习（DL）是机器学习里用多层神经网络的那一类；LLM 就处在深度学习里面', (head) => {
  const y0 = head.bottom + 14;
  const parts = [];
  // 左：嵌套层级
  parts.push(box(28, y0, 480, 372, { fill: '#FFF7EC', stroke: '#E8A33D', rx: 36, sw: 2 }));
  parts.push(T(56, y0 + 38, 'AI 人工智能', { fs: 20, w: 800, fill: '#B7631F' }));
  parts.push(T(56, y0 + 60, '目标：让机器完成需要智能的任务', { fs: 13.5, w: 500, fill: SUB }));
  parts.push(box(318, y0 + 18, 172, 32, { fill: '#FFFFFF', stroke: '#EEC3A0', rx: 16, sw: 1.2 }));
  parts.push(T(404, y0 + 39, '规则路线 · 专家系统', { fs: 12.5, w: 700, fill: '#B7631F', anchor: 'middle' }));

  parts.push(box(64, y0 + 76, 408, 274, { fill: C.blueBg, stroke: '#7DA4C8', rx: 30, sw: 2 }));
  parts.push(T(92, y0 + 108, 'ML 机器学习', { fs: 19, w: 800, fill: '#1F4E79' }));
  parts.push(T(92, y0 + 129, '方法：人准备数据，机器从数据里学规则', { fs: 13, w: 500, fill: SUB }));

  parts.push(box(108, y0 + 140, 320, 190, { fill: C.greenBg, stroke: C.green, rx: 26, sw: 2 }));
  parts.push(T(136, y0 + 172, 'DL 深度学习', { fs: 18, w: 800, fill: C.green }));
  parts.push(T(136, y0 + 192, '实现：多层神经网络做函数逼近', { fs: 12.5, w: 500, fill: SUB }));
  parts.push(T(136, y0 + 214, '如 CNN · Transformer', { fs: 12.5, w: 700, fill: C.green }));
  parts.push(box(166, y0 + 238, 204, 58, { fill: C.green, stroke: C.green, rx: 18 }));
  parts.push(T(268, y0 + 264, 'LLM 大语言模型', { fs: 16.5, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
  parts.push(T(268, y0 + 284, '本书的主角，就在 DL 这一层', { fs: 11.5, w: 500, fill: '#DDF0E4', anchor: 'middle' }));
  parts.push(T(310, y0 + 346, '如决策树 · SVM', { fs: 12.5, w: 700, fill: '#1F4E79', anchor: 'middle' }));

  // 右：三层解释卡
  const rx = 532, rw = 400;
  const cards = [
    { tag: 'AI', color: '#B7631F', bg: '#FFF7EC', bd: '#EEC3A0', title: '目标：让机器表现出智能', desc: '识别猫狗、理解一句话、下棋、开车…… 规则路线也属于 AI，但不属于机器学习。' },
    { tag: 'ML', color: '#1F4E79', bg: C.blueBg, bd: C.blueBd, title: '方法：从数据里学规则', desc: '传统编程是“人写规则”；机器学习反过来——人准备数据，机器自己学出规则。' },
    { tag: 'DL', color: C.green, bg: C.greenBg, bd: C.greenBd, title: '实现：多层神经网络', desc: '用很多层小计算单元去逼近复杂规律；Transformer 和 LLM 都是这一层的产物。' },
  ];
  cards.forEach((c, i) => {
    const y = y0 + i * 128;
    parts.push(box(rx, y, rw, 114, { fill: c.bg, stroke: c.bd, rx: 16 }));
    parts.push(box(rx + 16, y + 16, 54, 26, { fill: c.color, stroke: c.color, rx: 13 }));
    parts.push(T(rx + 43, y + 34, c.tag, { fs: 13.5, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
    parts.push(T(rx + 82, y + 35, c.title, { fs: 15.5, w: 800, fill: INK }));
    wrapText(c.desc, rw - 36, 13).forEach((l, k) => parts.push(T(rx + 18, y + 64 + k * 20, l, { fs: 13, w: 500, fill: SUB })));
  });
  const by = y0 + 392;
  parts.push(box(28, by, 904, 46, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 29, '记住：AI ⊃ ML ⊃ DL；LLM 不是和它们并列的概念，而是长在 DL 里的一个后代', { fs: 15, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 46 };
}));

// ================= 15. Ch1：三种机器学习方式 =================
save('ch01-three-learning', build('1', '三种机器学习方式：怎么给数据，就怎么学', '监督学习有标准答案、无监督学习自己找结构、强化学习在环境里试错拿奖励', (head) => {
  const y0 = head.bottom + 14;
  const parts = [];
  const cols = [
    { x: 28, title: '监督学习', sub: '带标签的题，照着答案学', color: C.blue, bg: C.blueBg, bd: C.blueBd, rows: [['数据形态', '(输入, 标签) 配对'], ['学习信号', '人工标注的答案'], ['典型任务', '分类（垃圾邮件）、回归（房价）'], ['生活类比', '老师把答案写在一旁']] },
    { x: 336, title: '无监督学习', sub: '没有答案，自己找结构', color: C.purple, bg: C.purpleBg, bd: C.purpleBd, rows: [['数据形态', '只有输入，没有标签'], ['学习信号', '数据内部的结构'], ['典型任务', '聚类（用户分群）、降维（PCA）'], ['生活类比', '把散落的珠子按颜色归堆']] },
    { x: 644, title: '强化学习', sub: '做动作、看奖励、改策略', color: C.green, bg: C.greenBg, bd: C.greenBd, rows: [['数据形态', '(状态, 动作, 奖励) 序列'], ['学习信号', '环境反馈的奖励'], ['典型任务', '游戏 AI、机器人、推荐、RLHF'], ['生活类比', '下棋：赢了加分，输了扣分']] },
  ];
  cols.forEach((c, idx) => {
    const w = 288;
    parts.push(box(c.x, y0, w, 392, { fill: '#FFFFFF', stroke: '#E1D9CA', shadow: true }));
    parts.push(box(c.x + 14, y0 + 14, 148, 28, { fill: c.color, stroke: c.color, rx: 14 }));
    parts.push(T(c.x + 88, y0 + 33, c.title, { fs: 13.5, w: 800, fill: '#FFFFFF', anchor: 'middle' }));
    parts.push(T(c.x + 16, y0 + 64, c.sub, { fs: 13, w: 600, fill: SUB }));
    // 示意图
    const gx = c.x + 16, gy = y0 + 82, gw = w - 32, gh = 104;
    parts.push(box(gx, gy, gw, gh, { fill: c.bg, stroke: c.bd, rx: 12 }));
    if (idx === 0) {
      [['邮件 A', '垃圾', 0], ['邮件 B', '正常', 1], ['邮件 C', '正常', 2]].forEach(([a, b, i]) => {
        const yy = gy + 8 + i * 24;
        parts.push(box(gx + 16, yy, 76, 20, { fill: '#FFFFFF', stroke: c.bd, rx: 8 }));
        parts.push(T(gx + 54, yy + 14, a, { fs: 11.5, w: 600, fill: INK, anchor: 'middle' }));
        parts.push(T(gx + 104, yy + 14, '→', { fs: 13, w: 700, fill: MUTE }));
        parts.push(box(gx + 128, yy, 84, 20, { fill: c.color, stroke: c.color, rx: 8 }));
        parts.push(T(gx + 170, yy + 14, b + ' ✓', { fs: 11.5, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
      });
      parts.push(T(gx + gw / 2, gy + 96, '有标签的 (输入, 答案) 对', { fs: 11.5, w: 600, fill: c.color, anchor: 'middle' }));
    } else if (idx === 1) {
      const pts = [[54, 34], [78, 58], [42, 68], [92, 30], [70, 42], [178, 38], [200, 62], [160, 66], [184, 76], [128, 78], [110, 54], [134, 36]];
      const cols2 = [c.color, C.orange, '#3B82A0'];
      pts.forEach(([dx, dy], i) => parts.push(`<circle cx="${gx + dx}" cy="${gy + dy}" r="7" fill="${cols2[i % 3]}" opacity="0.85"/>`));
      parts.push(T(gx + gw / 2, gy + 96, '没人贴标签，算法自己把相似的归成几群', { fs: 11.5, w: 600, fill: c.purple, anchor: 'middle' }));
    } else {
      parts.push(box(gx + 16, gy + 26, 76, 34, { fill: '#FFFFFF', stroke: c.bd, rx: 10 }));
      parts.push(T(gx + 54, gy + 48, 'Agent', { fs: 12.5, w: 700, fill: INK, anchor: 'middle' }));
      parts.push(box(gx + 168, gy + 26, 86, 34, { fill: '#FFFFFF', stroke: c.bd, rx: 10 }));
      parts.push(T(gx + 211, gy + 48, '环境', { fs: 12.5, w: 700, fill: INK, anchor: 'middle' }));
      parts.push(arrow(gx + 96, gy + 36, gx + 164, gy + 36, { color: c.color, marker: 'arr', sw: 1.8 }));
      parts.push(T(gx + 130, gy + 28, '动作', { fs: 11, w: 600, fill: c.color, anchor: 'middle' }));
      parts.push(arrow(gx + 164, gy + 52, gx + 96, gy + 52, { color: ORANGE, marker: 'arr-o', sw: 1.8 }));
      parts.push(T(gx + 130, gy + 68, '奖励', { fs: 11, w: 600, fill: ORANGE, anchor: 'middle' }));
      parts.push(T(gx + gw / 2, gy + 96, '在环境里试错，按奖励改策略', { fs: 11.5, w: 600, fill: c.green, anchor: 'middle' }));
    }
    // 四行说明
    c.rows.forEach(([k, v], i) => {
      const y = y0 + 206 + i * 44;
      parts.push(T(c.x + 18, y, k, { fs: 12, w: 700, fill: c.color }));
      wrapText(v, w - 36, 13).forEach((l, li) => parts.push(T(c.x + 18, y + 19 + li * 18, l, { fs: 13, w: 500, fill: SUB })));
    });
  });
  const by = y0 + 412;
  parts.push(box(28, by, 904, 46, { fill: '#17324D', stroke: '#17324D', rx: 14 }));
  parts.push(T(480, by + 29, '一句话：监督看“标签”，无监督找“结构”，强化看“奖励”；LLM 训练里的自监督是无监督的一个特例', { fs: 15, w: 700, fill: '#FFFFFF', anchor: 'middle' }));
  return { parts, bottom: by + 46 };
}));
