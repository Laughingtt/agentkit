// 生成全书知识树 SVG（根 → 7 个知识层级 → 42 章 → 概念叶子）。
//
// runnable: yes
// 用法：node tools/gen_knowledge_tree.mjs
// 输出：assets/images/15-knowledge-tree.svg
//
// 为什么用脚本生成：42 章 × 3–5 个叶子共 170 多个节点，手写坐标极易重叠或错位；
// 数据与布局分离后，改章名/换叶子只需改下面的 DATA，再跑一遍即可。
// 脚本会断言每行标题与叶子标签不超出可用宽度，超出会直接报错而不是悄悄生成坏图。

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUT = path.join(ROOT, 'assets/images/15-knowledge-tree.svg');

const W = 1000;
const MARGIN_L = 28;
const MARGIN_R = 28;
const TREE_X = 44;        // 主干竖线 x
const PART_X = 68;        // Part 卡片左边
const PART_W = 904;       // Part 卡片宽度（68..972）
const PART_HEADER_H = 54;
const CH_SPINE_X = 86;    // Part 内章节脊线 x
const CH_X = 104;         // 章节点卡片左边
const CH_W = 296;         // 章节点卡片宽度（104..400）
const CH_H = 34;
const ROW_PITCH = 42;
const LEAF_X = 420;       // 概念叶子起始 x
const LEAF_RIGHT = 950;   // 概念叶子最右边界
const LEAF_H = 24;
const LEAF_FONT = 14.5;
const CH_FONT = 18;
const CH_TITLE_MAX = 226;
const START_PILL_X = 888; // Ch1 行的“起点”标签

const PARTS = [
  {
    id: 1,
    title: '模型基础',
    question: '模型是什么、怎么训练出来',
    accent: '#4E86BD',
    bg: '#EAF2FA',
    border: '#B7D0E8',
    chapters: [
      { num: 1, title: 'AI / ML / DL 概览', leaves: ['AI ⊃ ML ⊃ DL', '三条技术路线', '三种学习方式'] },
      { num: 2, title: '神经网络与深度学习', leaves: ['神经元', '激活函数', '反向传播', '优化器', '正则化/归一化'] },
      { num: 3, title: 'Transformer 与注意力', leaves: ['Q·K·V', '注意力公式', '多头注意力', '位置编码', 'KV cache'] },
      { num: 4, title: '预训练与微调', leaves: ['预训练', 'SFT 微调', 'LoRA', '指令微调'] },
      { num: 5, title: 'RLHF 与对齐', leaves: ['奖励模型', 'PPO', 'DPO', '对齐'] },
    ],
  },
  {
    id: 2,
    title: '演进脉络',
    question: '从模型走到 Agent 的来路',
    accent: '#6B5B95',
    bg: '#F2EEF8',
    border: '#CFC3E5',
    chapters: [
      { num: 6, title: 'LLM 家族编年史', leaves: ['BERT / GPT / T5', 'LLaMA / Qwen', '开源与闭源'] },
      { num: 7, title: '现代 LLM 关键变体', leaves: ['MoE 专家混合', 'GQA', 'RoPE', '长上下文'] },
      { num: 8, title: 'Agent 五十年演进', leaves: ['符号主义', '反应式 Agent', '认知架构', 'LLM Agent'] },
      { num: 9, title: 'MCP 与 A2A 的诞生', leaves: ['MCP', 'A2A', 'x402 / AP2', 'AG-UI'] },
      { num: 10, title: '从模型到 Agent', leaves: ['工具调用', '记忆', '主循环', '上下文'] },
    ],
  },
  {
    id: 3,
    title: 'Agent 原理',
    question: 'Agent 内部由哪些零件组成',
    accent: '#2E7D5B',
    bg: '#E6F3EC',
    border: '#B4D8C4',
    chapters: [
      { num: 11, title: 'Agent 认知架构', leaves: ['感知', '记忆', '规划', '行动'] },
      { num: 12, title: '三大范式', leaves: ['ReAct', 'Reflexion', 'Plan-and-Execute'] },
      { num: 13, title: '记忆机制', leaves: ['短期记忆', '长期记忆', '检索', '遗忘'] },
      { num: 14, title: '多 Agent 协作', leaves: ['编排者', '子 Agent', '任务交接', '冲突处理'] },
      { num: 15, title: '混合系统', leaves: ['规则', '检索', '小模型', '中心大模型'] },
      { num: 16, title: '小结与衔接', leaves: ['原理回顾', '常见误解', '下一站 Part 4'] },
    ],
  },
  {
    id: 4,
    title: 'Harness 工程',
    question: '模型之外的外壳管什么',
    accent: '#D9772B',
    bg: '#FCEEDF',
    border: '#EEC3A0',
    chapters: [
      { num: 17, title: 'Harness 导览', leaves: ['七项职责', '主循环', '模型 vs 外壳'] },
      { num: 18, title: 'MCP 协议', leaves: ['工具接入', 'Streamable HTTP', '安全边界'] },
      { num: 19, title: 'A2A 协议', leaves: ['任务生命周期', 'Agent 协作', '安全'] },
      { num: 20, title: '上下文工程与记忆', leaves: ['上下文窗口', '压缩', '记忆写入', '检索'] },
      { num: 21, title: '权限、隔离与钩子', leaves: ['权限三档', '沙箱', 'hooks', '审批'] },
      { num: 22, title: '小结与衔接', leaves: ['七项职责', '职责速查表', '下一站 Part 5'] },
    ],
  },
  {
    id: 5,
    title: '功能实现',
    question: '亲手把功能写出来',
    accent: '#4E86BD',
    bg: '#EAF2FA',
    border: '#B7D0E8',
    chapters: [
      { num: 23, title: 'Tool Calling 与 RAG', leaves: ['工具契约', '调用闭环', '检索增强', 'RAG'] },
      { num: 24, title: '记忆与规划', leaves: ['三层记忆', 'Plan-and-Execute', 'Reflection', '升级信号'] },
      { num: 25, title: '多 Agent 协作', leaves: ['分工', '传话', '共享状态', '冲突'] },
      { num: 26, title: 'Code Execution', leaves: ['代码执行', '沙箱', '超时限额', '出错恢复'] },
      { num: 27, title: '协议集成', leaves: ['MCP 客户端', 'A2A', 'x402 支付', '协议选型'] },
      { num: 28, title: '小结与衔接', leaves: ['六块怎么咬合', '通用要素自检', '下一站 Part 6'] },
    ],
  },
  {
    id: 6,
    title: '工业落地',
    question: '安全上线与长期运行',
    accent: '#6B5B95',
    bg: '#F2EEF8',
    border: '#CFC3E5',
    chapters: [
      { num: 29, title: 'LLM-native 可观测性', leaves: ['trace 轨迹', '指标', '成本归因', '日志'] },
      { num: 30, title: 'Evaluation', leaves: ['评测集', 'LLM-as-judge', '聚合门禁', '护栏'] },
      { num: 31, title: 'Security 与红队', leaves: ['提示注入', '红队测试', '回归用例', '四道闸门'] },
      { num: 32, title: '模型路由器与成本控制', leaves: ['模型路由', '前缀缓存', '推测解码', '成本控制'] },
      { num: 33, title: '合规与标准', leaves: ['风险分级', 'EU AI Act', '审计留痕'] },
      { num: 34, title: '真实案例与全书小结', leaves: ['三个案例', '30 天清单', '知识地图'] },
    ],
  },
  {
    id: 7,
    title: '实战与进阶',
    question: '把它做成、跑稳、调好、评准',
    accent: '#2E7D5B',
    bg: '#E6F3EC',
    border: '#B4D8C4',
    chapters: [
      { num: 35, title: '部署与运行可靠性', leaves: ['runtime', 'checkpoint', '幂等重试', 'HITL 审批'] },
      { num: 36, title: 'mini coding agent 项目', leaves: ['主循环', '权限/沙箱', '会话树', 'trace/评测'] },
      { num: 37, title: '调试 Agent', leaves: ['trace 时间线', '最小复现', '二分定位', '回归用例'] },
      { num: 38, title: '指令与结构化输出设计', leaves: ['系统提示', 'JSON Schema', '校验修复', '工具描述'] },
      { num: 39, title: 'Agent 级评测与基准', leaves: ['SWE-bench / GAIA', '任务成功率', '轨迹与成本'] },
      { num: 40, title: 'Coding Agent 产品对照', leaves: ['编辑格式', '仓库检索', '产品对照', 'plan mode'] },
      { num: 41, title: '浏览器与 Computer-use', leaves: ['看→想→点→验', 'DOM/截图', '安全可撤销'] },
      { num: 42, title: '后训练与微调选读', leaves: ['轨迹数据', 'SFT', 'RLVR/GRPO', '奖励设计'] },
    ],
  },
];

// 粗略字宽估算：中文按 1em，ASCII 按 0.57em，空格/间隔号按 0.4em。
// 宁可估宽一点，避免文字溢出卡片或与相邻标签相撞。
function textW(s, fs) {
  let w = 0;
  for (const ch of String(s)) {
    if (/[\u3000-\u9fff\uff00-\uffef]/.test(ch)) w += fs * 1.02;
    else if (/\s|·/.test(ch)) w += fs * 0.42;
    else w += fs * 0.57;
  }
  return w;
}

function esc(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function leafLayout(leaves, part, rowNum) {
  const gap = 6;
  const padL = 24; // 叶子小圆点 + 左边距
  const padR = 10;
  const maxRight = LEAF_RIGHT;
  let x = LEAF_X;
  const chips = [];
  for (const label of leaves) {
    const w = Math.ceil(textW(label, LEAF_FONT) + padL + padR);
    if (x + w > maxRight) {
      throw new Error(`Ch${rowNum} 叶子超出宽度：${label}（需要到 x=${x + w}，上限 ${maxRight}）`);
    }
    chips.push({ x, w, label });
    x += w + gap;
  }
  return chips;
}

function build() {
  const out = [];
  const partLayouts = [];
  let y = 232;

  for (const part of PARTS) {
    // 校验章标题宽度
    for (const ch of part.chapters) {
      const titleW = textW(ch.title, CH_FONT);
      if (titleW > CH_TITLE_MAX) {
        throw new Error(`Ch${ch.num} 标题过宽：${ch.title}（${titleW.toFixed(0)} > ${CH_TITLE_MAX}）`);
      }
    }
    const rowsTop = y + PART_HEADER_H + 8;
    const n = part.chapters.length;
    const lastRowTop = rowsTop + (n - 1) * ROW_PITCH;
    const bottom = lastRowTop + CH_H + 10;
    partLayouts.push({ part, top: y, rowsTop, lastRowTop, bottom });
    y = bottom + 16;
  }
  const H = y - 16 + 28;

  out.push(`<?xml version="1.0" encoding="UTF-8"?>`);
  out.push(`<!-- 用途：全书知识树——根（AI → Agent 知识）→ 7 个知识层级（Part 1–7）→ 42 章 → 每章概念叶子。由 tools/gen_knowledge_tree.mjs 生成。 -->`);
  out.push(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-labelledby="t15 d15">`);
  out.push(`  <title id="t15">全书知识树：从根到叶的 7 层 42 章</title>`);
  out.push(`  <desc id="d15">根节点是 AI 与 Agent 知识，往下分出 7 个知识层级（对应 Part 1 到 Part 7），每个层级分出对应章节，每章再分出关键概念叶子。</desc>`);
  out.push(`  <defs>
    <style>
      text { font-family: "PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Hiragino Sans GB",sans-serif; }
      .title { font-size: 30px; font-weight: 800; fill: #17324D; }
      .badge { font-size: 13px; font-weight: 800; fill: #FFFFFF; }
      .root-title { font-size: 25px; font-weight: 800; fill: #FFFFFF; }
      .part-title { font-size: 19px; font-weight: 800; fill: #17324D; }
      .ch-badge { font-size: 12px; font-weight: 800; }
      .ch-title { font-size: 17px; font-weight: 700; fill: #17324D; }
      .leaf-text { font-size: 14px; font-weight: 500; fill: #3F5468; }
    </style>
    <filter id="shadow" x="-12%" y="-10%" width="124%" height="130%">
      <feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#17324D" flood-opacity="0.09"/>
    </filter>
  </defs>`);
  out.push(`  <rect width="${W}" height="${H}" fill="#F7F3EA"/>`);
  out.push(`  <circle cx="930" cy="52" r="170" fill="#EFE7D8" opacity="0.45"/>`);

  // 标题区
  out.push(`  <text x="${MARGIN_L}" y="56" class="title">全书知识树</text>`);

  // 根节点
  out.push(`  <g filter="url(#shadow)">`);
  out.push(`    <rect x="330" y="88" width="340" height="84" rx="20" fill="#17324D"/>`);
  out.push(`  </g>`);
  out.push(`  <text x="500" y="138" text-anchor="middle" class="root-title">AI → Agent 知识树</text>`);

  // 主干与到各 Part 的分支
  const firstHeaderCy = partLayouts[0].top + PART_HEADER_H / 2;
  const lastHeaderCy = partLayouts[partLayouts.length - 1].top + PART_HEADER_H / 2;
  out.push(`  <path d="M 500 172 V 204 H ${TREE_X} V ${lastHeaderCy}" fill="none" stroke="#8C9AAE" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`);
  for (const pl of partLayouts) {
    const cy = pl.top + PART_HEADER_H / 2;
    out.push(`  <line x1="${TREE_X}" y1="${cy}" x2="${PART_X}" y2="${cy}" stroke="${pl.part.accent}" stroke-width="2.5"/>`);
    out.push(`  <circle cx="${TREE_X}" cy="${cy}" r="4" fill="${pl.part.accent}"/>`);
  }

  // 7 个 Part 卡片
  for (const pl of partLayouts) {
    const { part, top, rowsTop, bottom } = pl;
    out.push(`  <!-- Part ${part.id} ${esc(part.title)} -->`);
    out.push(`  <g filter="url(#shadow)">`);
    out.push(`    <rect x="${PART_X}" y="${top}" width="${PART_W}" height="${bottom - top}" rx="18" fill="${part.bg}" stroke="${part.border}" stroke-width="1.8"/>`);
    out.push(`  </g>`);
    out.push(`  <rect x="${PART_X + 16}" y="${top + 14}" width="64" height="26" rx="13" fill="${part.accent}"/>`);
    out.push(`  <text x="${PART_X + 48}" y="${top + 32}" text-anchor="middle" class="badge">Part ${part.id}</text>`);
    out.push(`  <text x="${PART_X + 94}" y="${top + 35}" class="part-title">${esc(part.title)}</text>`);

    // 章节脊线
    const spineTop = top + PART_HEADER_H + 10;
    const spineBottom = rowsTop + (part.chapters.length - 1) * ROW_PITCH + CH_H / 2;
    out.push(`  <line x1="${CH_SPINE_X}" y1="${spineTop}" x2="${CH_SPINE_X}" y2="${spineBottom}" stroke="${part.accent}" stroke-width="2" opacity="0.55"/>`);

    for (let i = 0; i < part.chapters.length; i++) {
      const ch = part.chapters[i];
      const rowTop = rowsTop + i * ROW_PITCH;
      const cy = rowTop + CH_H / 2;
      const chips = leafLayout(ch.leaves, part, ch.num);

      // 分支线：脊线 → 章节节点
      out.push(`  <line x1="${CH_SPINE_X}" y1="${cy}" x2="${CH_X}" y2="${cy}" stroke="${part.accent}" stroke-width="2" opacity="0.7"/>`);
      out.push(`  <circle cx="${CH_SPINE_X}" cy="${cy}" r="3" fill="${part.accent}"/>`);

      // 章节点卡片
      out.push(`  <rect x="${CH_X}" y="${rowTop}" width="${CH_W}" height="${CH_H}" rx="9" fill="#FFFFFF" stroke="${part.border}" stroke-width="1.3"/>`);
      out.push(`  <rect x="${CH_X + 8}" y="${rowTop + 7}" width="42" height="20" rx="6" fill="${part.accent}"/>`);
      out.push(`  <text x="${CH_X + 29}" y="${rowTop + 21.5}" text-anchor="middle" class="ch-badge" fill="#FFFFFF">Ch${ch.num}</text>`);
      out.push(`  <text x="${CH_X + 58}" y="${rowTop + 22.5}" class="ch-title">${esc(ch.title)}</text>`);


      // 分支线：章节 → 概念叶子
      out.push(`  <line x1="${CH_X + CH_W}" y1="${cy}" x2="${LEAF_X - 8}" y2="${cy}" stroke="${part.accent}" stroke-width="1.6" opacity="0.5"/>`);
      out.push(`  <circle cx="${LEAF_X - 8}" cy="${cy}" r="2.6" fill="${part.accent}" opacity="0.8"/>`);

      // 概念叶子
      for (const chip of chips) {
        out.push(`  <rect x="${chip.x}" y="${cy - LEAF_H / 2}" width="${chip.w}" height="${LEAF_H}" rx="12" fill="#FFFFFF" stroke="${part.border}" stroke-width="1.2"/>`);
        out.push(`  <circle cx="${chip.x + 11}" cy="${cy}" r="3" fill="${part.accent}"/>`);
        out.push(`  <text x="${chip.x + 19}" y="${cy + 5}" class="leaf-text">${esc(chip.label)}</text>`);
      }
    }
  }

  out.push(`</svg>`);
  out.push('');

  return { svg: out.join('\n'), height: H };
}

const { svg, height } = build();
fs.writeFileSync(OUT, svg, 'utf8');
console.log(`已生成 ${path.relative(ROOT, OUT)}（${W}×${height}，${PARTS.length} 个 Part，${PARTS.reduce((n, p) => n + p.chapters.length, 0)} 章）`);
