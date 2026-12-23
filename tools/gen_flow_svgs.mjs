// 把 mermaid 的 graph / flowchart / stateDiagram 块渲染成统一风格的 SVG。
// 输入：tools/mermaid-source.json（由 extract_mermaid.mjs 生成）
// 输出：assets/images/guides/chNN-guide.svg（章导览）
//       assets/images/diagrams/<slug>.svg（正文图解）
//
// runnable: yes
// 用法：node tools/gen_flow_svgs.mjs

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  W, INK, SUB, MUTE, ORANGE, PARTS, esc, wrapText, header, footer, svgDoc, textW, pill, pathRound,
} from './svg-kit.mjs';
import { BODY_META } from './diagram-meta.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);

const entries = JSON.parse(fs.readFileSync('tools/mermaid-source.json', 'utf8'));

// ---------- 标签清理 ----------
function cleanLabel(s) {
  return String(s)
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/&quot;/g, '"')
    .replace(/<[^>]+>/g, '')
    .trim();
}
function unquote(s) {
  s = String(s).trim();
  if ((s.startsWith('"') && s.endsWith('"')) || (s.startsWith("'") && s.endsWith("'"))) return s.slice(1, -1);
  return s;
}

// ---------- 解析 flow / graph ----------
function parseFlow(src) {
  const lines = src.split('\n').map((l) => l.trim()).filter(Boolean);
  const dir = /\b(LR|RL)\b/.test(lines[0]) ? 'LR' : 'TD';
  const nodes = new Map();
  const edges = [];
  const groups = [];
  const styleMap = new Map();
  const stack = [];
  let order = 0;

  const ensure = (id, def) => {
    if (!nodes.has(id)) {
      nodes.set(id, {
        id, label: id, shape: 'rect', group: stack.length ? stack[stack.length - 1].id : null,
        order: order++, style: styleMap.get(id) || null,
      });
    }
    const n = nodes.get(id);
    if (def) {
      if (def.label != null) n.label = def.label;
      if (def.shape) n.shape = def.shape;
      if (!n.group && stack.length) n.group = stack[stack.length - 1].id;
    }
    if (styleMap.has(id)) n.style = styleMap.get(id);
    return n;
  };

  const parseRef = (s, pos) => {
    const m = /^([A-Za-z0-9_\u4e00-\u9fff]+)/.exec(s.slice(pos));
    if (!m) return null;
    const id = m[1];
    let p = pos + id.length;
    let label = null, shape = 'rect';
    const rest = s.slice(p);
    if (rest.startsWith('((...))')) { /* never */ }
    if (rest.startsWith('((')) {
      const end = s.indexOf('))', p + 2);
      if (end > 0) { label = s.slice(p + 2, end); shape = 'circle'; p = end + 2; }
    } else if (rest.startsWith('[(')) {
      const end = s.indexOf(')]', p + 2);
      if (end > 0) { label = s.slice(p + 2, end); shape = 'db'; p = end + 2; }
    } else if (rest.startsWith('[')) {
      let depth = 0, end = -1;
      for (let i = p; i < s.length; i++) {
        if (s[i] === '[') depth++;
        else if (s[i] === ']') { depth--; if (depth === 0) { end = i; break; } }
      }
      if (end > 0) { label = s.slice(p + 1, end); shape = 'rect'; p = end + 1; }
    } else if (rest.startsWith('{')) {
      const end = s.indexOf('}', p + 1);
      if (end > 0) { label = s.slice(p + 1, end); shape = 'decision'; p = end + 1; }
    } else if (rest.startsWith('(')) {
      const end = s.indexOf(')', p + 1);
      if (end > 0) { label = s.slice(p + 1, end); shape = 'circle'; p = end + 1; }
    }
    if (label != null) label = cleanLabel(unquote(label));
    return { id, label, shape, pos: p };
  };

  const parseStatement = (s) => {
    let pos = 0;
    let prev = null;
    while (pos < s.length) {
      while (pos < s.length && /\s/.test(s[pos])) pos++;
      if (pos >= s.length) break;
      const ref = parseRef(s, pos);
      if (!ref) break;
      pos = ref.pos;
      const node = ensure(ref.id, ref.label != null ? { label: ref.label, shape: ref.shape } : null);
      if (prev) {
        prev.to = node.id;
        edges.push({ from: prev.from, to: node.id, type: prev.type, label: prev.label, order: edges.length });
      }
      prev = null;
      while (pos < s.length && /\s/.test(s[pos])) pos++;
      const am = /^(<-->|-\.->|-->|---)/.exec(s.slice(pos));
      let arrowType = null, elabel = '';
      if (am) {
        arrowType = am[1] === '-.->' ? 'dashed' : am[1] === '<-->' ? 'bi' : am[1] === '---' ? 'plain' : 'solid';
        pos += am[1].length;
      } else {
        // mermaid 的虚线带文字写法：A -.文字.-> B 或 A -. "文字" .-> B
        const dm = /^-\.\s*(.*?)\s*\.->/.exec(s.slice(pos));
        if (dm) {
          arrowType = 'dashed';
          elabel = cleanLabel(unquote(dm[1]));
          pos += dm[0].length;
        }
      }
      if (!arrowType) break;
      while (pos < s.length && /\s/.test(s[pos])) pos++;
      if (s[pos] === '|') {
        const end = s.indexOf('|', pos + 1);
        if (end > 0) { elabel = cleanLabel(unquote(s.slice(pos + 1, end))); pos = end + 1; }
      }
      while (pos < s.length && /\s/.test(s[pos])) pos++;
      prev = { from: node.id, type: arrowType, label: elabel };
    }
  };

  for (const line of lines.slice(1)) {
    if (!line || line.startsWith('%%')) continue;
    if (/^(classDef|class|linkStyle|click|direction)\b/.test(line)) continue;
    if (/^subgraph\b/.test(line)) {
      const rest = line.replace(/^subgraph\s*/, '').trim();
      let id, title;
      let m = /^"(.+)"$/.exec(rest);
      if (m) { title = m[1]; id = `__g${groups.length}`; }
      else {
        m = /^([^\s\[]+)\s*\[(.+)\]$/.exec(rest);
        if (m) { id = m[1]; title = unquote(m[2]); }
        else { id = rest; title = rest; }
      }
      const g = { id, title: cleanLabel(title), parent: stack.length ? stack[stack.length - 1].id : null, order: groups.length, style: styleMap.get(id) || null };
      groups.push(g);
      stack.push(g);
      continue;
    }
    if (/^end$/.test(line)) { stack.pop(); continue; }
    if (/^style\s+/.test(line)) {
      const m = /^style\s+(\S+)\s+(.+)$/.exec(line);
      if (m) {
        const cls = styleClass(m[2]);
        styleMap.set(m[1], cls);
        if (nodes.has(m[1])) nodes.get(m[1]).style = cls;
        const g = groups.find((x) => x.id === m[1]);
        if (g) g.style = cls;
      }
      continue;
    }
    parseStatement(line);
  }
  for (const n of nodes.values()) if (styleMap.has(n.id)) n.style = styleMap.get(n.id);
  return { dir, nodes: [...nodes.values()], edges, groups };
}

function styleClass(styleStr) {
  const s = styleStr.toLowerCase();
  if (/ffd6d6|ffe0e0|ffe8e8|c00|#c0|d98|e05/.test(s)) return 'danger';
  if (/e8f4ff|dceeff|b7d0e8/.test(s)) return 'cool';
  if (/fff4e8|ffe6cc|fff4e0|fff9e0/.test(s)) return 'warm';
  if (/e8ffe8|e6f3ec/.test(s)) return 'green';
  if (/f0e8ff/.test(s)) return 'purple';
  if (/d6d6ff/.test(s)) return 'lavender';
  return 'plain';
}

// ---------- 解析 stateDiagram-v2 ----------
function parseState(src) {
  const lines = src.split('\n').map((l) => l.trim()).filter(Boolean);
  const nodes = new Map();
  const edges = [];
  const alias = new Map();
  const ensure = (id, label, shape) => {
    if (!nodes.has(id)) nodes.set(id, { id, label: label ?? id, shape: shape || 'state', group: null, order: nodes.size, style: null });
    return nodes.get(id);
  };
  let startN = 0, endN = 0;
  for (const line of lines.slice(1)) {
    if (!line || line.startsWith('%%') || /^direction\b/.test(line)) continue;
    let m = /^state\s+"(.+)"\s+as\s+(\S+)$/.exec(line);
    if (m) { alias.set(m[2], m[1]); ensure(m[2], m[1], 'state'); continue; }
    m = /^state\s+(\S+)\s*\{/.test(line);
    if (m) { ensure(m[1], m[1], 'state'); continue; }
    m = /^([^\s:]+)\s*-->\s*([^\s:]+)\s*(?::\s*(.+))?$/.exec(line);
    if (m) {
      let [_, from, to, label] = m;
      label = label ? cleanLabel(label) : '';
      if (from === '[*]') from = `__start${++startN}`;
      if (to === '[*]') to = `__end${++endN}`;
      const fromShape = from.startsWith('__start') ? 'start' : from.startsWith('__end') ? 'end' : 'state';
      const toShape = to.startsWith('__start') ? 'start' : to.startsWith('__end') ? 'end' : 'state';
      ensure(from, from.startsWith('__') ? '' : alias.get(from) || from, fromShape);
      ensure(to, to.startsWith('__') ? '' : alias.get(to) || to, toShape);
      edges.push({ from, to, type: 'solid', label, order: edges.length });
    }
  }
  return { dir: 'TD', nodes: [...nodes.values()], edges, groups: [] };
}

// ---------- 尺寸与布局 ----------
const AVAIL_L = 28, AVAIL_R = 892, AVAIL_W = AVAIL_R - AVAIL_L;
const TITLE_FS = 16, SUB_FS = 13, EL_FS = 12.5;
const PAD_X = 14, PAD_Y = 10, LINE_T = 21, LINE_S = 18, NODE_GAP = 24, ROW_GAP = 50;

function dimsFor(n, maxW, maxTitleFs = TITLE_FS, maxSubFs = SUB_FS) {
  if (n.shape === 'start' || n.shape === 'end') return { w: 28, h: 28, tLines: [], sLines: [] };
  const raw = String(n.label).split('\n').map((x) => x.trim()).filter(Boolean);
  const title = raw[0] || n.id;
  const subs = raw.slice(1);
  const tLines = wrapText(title, maxW, maxTitleFs, true);
  const sLines = subs.flatMap((s) => wrapText(s, maxW, maxSubFs, false));
  const tw = Math.max(...tLines.map((l) => textW(l, maxTitleFs, true)), 0);
  const sw = Math.max(...sLines.map((l) => textW(l, maxSubFs, false)), 0);
  let w = Math.max(tw, sw) + PAD_X * 2;
  w = Math.max(w, 74);
  let h = tLines.length * LINE_T + (sLines.length ? 2 + sLines.length * LINE_S : 0) + PAD_Y * 2;
  h = Math.max(h, 44);
  return { w: Math.ceil(w), h: Math.ceil(h), tLines, sLines };
}

function computeRanks(graph) {
  const { nodes, edges } = graph;
  const idx = new Map(nodes.map((n, i) => [n.id, i]));
  const out = nodes.map(() => []);
  const incoming = nodes.map(() => []);
  for (const e of edges) {
    if (e.from === e.to) { e.back = true; continue; }
    const a = idx.get(e.from), b = idx.get(e.to);
    if (a == null || b == null) continue;
    out[a].push(e); incoming[b].push(e);
  }
  // DFS 找环上的回边
  const color = new Array(nodes.length).fill(0);
  const dfs = (u) => {
    color[u] = 1;
    for (const e of out[u]) {
      const v = idx.get(e.to);
      if (color[v] === 1) e.back = true;
      else if (color[v] === 0) dfs(v);
    }
    color[u] = 2;
  };
  for (let i = 0; i < nodes.length; i++) if (!color[i]) dfs(i);
  // Kahn 最长路径分层
  const indeg = new Array(nodes.length).fill(0);
  for (const list of incoming) for (const e of list) if (!e.back) indeg[idx.get(e.to)]++;
  const rank = new Array(nodes.length).fill(0);
  const q = [];
  for (let i = 0; i < nodes.length; i++) if (indeg[i] === 0) q.push(i);
  let head = 0;
  while (head < q.length) {
    const u = q[head++];
    for (const e of out[u]) {
      if (e.back) continue;
      const v = idx.get(e.to);
      rank[v] = Math.max(rank[v], rank[u] + 1);
      if (--indeg[v] === 0) q.push(v);
    }
  }
  for (const e of edges) {
    if (e.back) continue;
    const a = idx.get(e.from), b = idx.get(e.to);
    if (a != null && b != null && rank[b] <= rank[a]) e.back = true;
  }
  const R = Math.max(0, ...rank) + 1;
  const byRank = Array.from({ length: R }, () => []);
  nodes.forEach((n, i) => { n.rank = rank[i]; byRank[rank[i]].push(n); });
  const gOrder = new Map(graph.groups.map((g, i) => [g.id, i]));
  for (const row of byRank) row.sort((a, b) => {
    const ga = a.group ? gOrder.get(a.group) ?? 99 : 98;
    const gb = b.group ? gOrder.get(b.group) ?? 99 : 98;
    return ga - gb || a.order - b.order;
  });
  return { byRank, R };
}

function layoutGraph(graph, opts = {}) {
  const { nodes } = graph;
  const dir = opts.dir || graph.dir;
  let { byRank, R } = computeRanks(graph);
  const single = byRank.every((r) => r.length === 1);
  let mode;
  if (single && R > 4 && !opts.noSnake) mode = 'snake';
  else if (dir === 'LR') {
    // 先试列布局：列数 = R，要求每列 ≤ 3 个节点
    const maxPer = Math.max(...byRank.map((r) => r.length));
    if (R <= 6 && maxPer <= 3) {
      const colW = byRank.map((row) => Math.max(...row.map((n) => dimsFor(n, 150).w)));
      const total = colW.reduce((a, b) => a + b, 0) + (R - 1) * 46;
      mode = total <= AVAIL_W ? 'columns' : 'rows';
    } else mode = 'rows';
  } else mode = 'rows';

  // 分配尺寸/坐标
  const gapX = opts.gap || NODE_GAP;
  if (mode === 'rows') {
    let y = 0;
    for (const row of byRank) {
      let maxW = 195, dims;
      do {
        dims = row.map((n) => dimsFor(n, maxW));
        const total = dims.reduce((a, d) => a + d.w, 0) + (row.length - 1) * gapX;
        if (total <= AVAIL_W) break;
        maxW -= 12;
      } while (maxW > 104);
      const total = dims.reduce((a, d) => a + d.w, 0) + (row.length - 1) * gapX;
      const rowH = Math.max(...dims.map((d) => d.h));
      let x = AVAIL_L + (AVAIL_W - total) / 2;
      row.forEach((n, i) => {
        n.dims = dims[i];
        n.x = x; n.y = y + (rowH - dims[i].h) / 2;
        n.w = dims[i].w; n.h = dims[i].h; n.mode = 'row'; n.rowIndex = n.rank;
        x += dims[i].w + gapX;
      });
      y += rowH + (opts.rowGap || ROW_GAP);
    }
  } else if (mode === 'columns') {
    const colMaxW = 170;
    const rows = byRank.map((row) => row.map((n) => ({ n, d: dimsFor(n, colMaxW) })));
    const colW = rows.map((row) => Math.max(...row.map((x) => x.d.w)));
    const colH = rows.map((row) => row.reduce((a, x) => a + x.d.h, 0) + (row.length - 1) * 18);
    const maxH = Math.max(...colH);
    const totalW = colW.reduce((a, b) => a + b, 0) + (R - 1) * 46;
    let x = AVAIL_L + (AVAIL_W - totalW) / 2;
    rows.forEach((row, ci) => {
      let y = (maxH - colH[ci]) / 2;
      for (const { n, d } of row) {
        n.dims = d; n.x = x + (colW[ci] - d.w) / 2; n.y = y; n.w = d.w; n.h = d.h;
        n.mode = 'col'; n.colIndex = ci; n.colCx = x + colW[ci] / 2;
        y += d.h + 18;
      }
      x += colW[ci] + 46;
    });
  } else { // snake
    const per = R > 8 ? 4 : 4;
    const chunks = [];
    for (let i = 0; i < R; i += per) chunks.push(byRank.slice(i, i + per).map((r) => r[0]));
    let y = 0;
    chunks.forEach((chunk, ci) => {
      const visual = ci % 2 === 0 ? chunk : [...chunk].reverse();
      let maxW = 195, dims;
      do {
        dims = visual.map((n) => dimsFor(n, maxW));
        const total = dims.reduce((a, d) => a + d.w, 0) + (visual.length - 1) * NODE_GAP;
        if (total <= AVAIL_W) break;
        maxW -= 12;
      } while (maxW > 104);
      const total = dims.reduce((a, d) => a + d.w, 0) + (visual.length - 1) * NODE_GAP;
      const rowH = Math.max(...dims.map((d) => d.h));
      let x = AVAIL_L + (AVAIL_W - total) / 2;
      visual.forEach((n, i) => {
        n.dims = dims[i]; n.x = x; n.y = y + (rowH - dims[i].h) / 2;
        n.w = dims[i].w; n.h = dims[i].h; n.mode = 'snake'; n.rowIndex = ci;
        x += dims[i].w + NODE_GAP;
      });
      y += rowH + ROW_GAP;
    });
  }

  // 归一化：把 y 平移到 0 起（布局用内容坐标）
  const allNodes = nodes.filter((n) => n.shape !== 'start' && n.shape !== 'end' || n.x != null);
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const n of nodes) {
    if (n.x == null) continue;
    minX = Math.min(minX, n.x); minY = Math.min(minY, n.y);
    maxX = Math.max(maxX, n.x + n.w); maxY = Math.max(maxY, n.y + n.h);
  }
  // 子图包围盒
  const groupBoxes = [];
  for (const g of graph.groups) {
    const members = nodes.filter((n) => n.group === g.id && n.x != null);
    if (!members.length) continue;
    const x0 = Math.min(...members.map((n) => n.x)) - 12;
    const y0 = Math.min(...members.map((n) => n.y)) - 22;
    const x1 = Math.max(...members.map((n) => n.x + n.w)) + 12;
    const y1 = Math.max(...members.map((n) => n.y + n.h)) + 10;
    groupBoxes.push({ x: x0, y: y0, w: x1 - x0, h: y1 - y0, title: g.title, style: g.style || 'plain' });
    minX = Math.min(minX, x0); minY = Math.min(minY, y0); maxX = Math.max(maxX, x1); maxY = Math.max(maxY, y1);
  }
  // 整体居中到画布水平中心（预留右侧回边车道）
  const contentW = maxX - minX;
  const shiftX = Math.max(AVAIL_L, Math.round(AVAIL_L + (AVAIL_W - contentW) / 2)) - minX;
  const shiftY = -minY;
  for (const n of nodes) if (n.x != null) { n.x += shiftX; n.y += shiftY; }
  for (const b of groupBoxes) { b.x += shiftX; b.y += shiftY; }
  const bounds = { minX: minX + shiftX, maxX: maxX + shiftX, maxY: maxY + shiftY, mode };
  return { mode, groupBoxes, bounds };
}

// ---------- 绘制 ----------
const NODE_STYLE = {
  plain: { fill: '#FFFFFF', stroke: '#D9D2C3' },
  warm: { fill: '#FFF5E6', stroke: '#E8A33D' },
  cool: { fill: '#EAF4FF', stroke: '#7DA4C8' },
  danger: { fill: '#FDEAEA', stroke: '#D98A8A' },
  green: { fill: '#E9F6EE', stroke: '#7BB894' },
  purple: { fill: '#F3EEFB', stroke: '#A99AD0' },
  lavender: { fill: '#EEECFF', stroke: '#9C96E0' },
};

function renderFlow(entry, graph, opts = {}) {
  const part = PARTS[entry.part] || PARTS[1];
  const meta = BODY_META[entry.index];
  const isGuide = entry.isGuide;
  const badge = isGuide ? `Ch${entry.chapter} · 本章导览` : `Ch${entry.chapter} · 图解`;
  const title = isGuide ? entry.chapterTitle : (meta?.title || entry.h3 || entry.h2 || `Ch${entry.chapter} 图解`);
  const subtitle = isGuide ? String(entry.chapterSubtitle || '').replace(/\*\*|`/g, '') : (opts.subtitle || '');
  const right = isGuide ? `Part ${entry.part} · ${part.name}` : `Part ${entry.part} · ${part.name}`;
  const head = header({ badge, badgeColor: isGuide ? part.accent : ORANGE, title, subtitle, right });

  const { groupBoxes } = layoutGraph(graph, opts);
  const nodes = graph.nodes;
  const edges = graph.edges.filter((e) => {
    const a = nodes.find((n) => n.id === e.from), b = nodes.find((n) => n.id === e.to);
    return a && b && a.x != null && b.x != null;
  });

  // 内容整体下移
  const top = head.bottom + 14;
  for (const n of nodes) if (n.x != null) n.y += top;
  for (const g of groupBoxes) g.y += top;
  for (const n of nodes) if (n.x != null) { n.cx = n.x + n.w / 2; n.cy = n.y + n.h / 2; }

  const edgePaths = [];
  const edgeLabels = [];
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  const pairTotal = {};
  for (const e of edges) { if (e.from === e.to) continue; const k = e.from + '>' + e.to; pairTotal[k] = (pairTotal[k] || 0) + 1; }
  const pairSeen = {};
  let lane = 0;
  const bodyMaxRight = Math.max(...nodes.filter((n) => n.x != null).map((n) => n.x + n.w), 0);
  const laneBase = Math.max(AVAIL_R + 12, bodyMaxRight + 14);

  for (const e of edges) {
    const a = nodeMap.get(e.from), b = nodeMap.get(e.to);
    const dash = e.type === 'dashed' ? ' stroke-dasharray="6 5"' : '';
    const markerEnd = e.type === 'plain' ? '' : ' marker-end="url(#arr)"';
    const markerStart = e.type === 'bi' ? ' marker-start="url(#arr-s)"' : '';
    const stroke = e.type === 'dashed' ? '#8C9AAE' : '#7D8BA1';
    if (e.from === e.to) {
      const path = `M ${a.cx - 12} ${a.y} C ${a.cx - 28} ${a.y - 34}, ${a.cx + 28} ${a.y - 34}, ${a.cx + 12} ${a.y}`;
      edgePaths.push(`<path d="${path}" fill="none" stroke="${stroke}" stroke-width="2"${dash}${markerEnd}/>`);
      if (e.label) edgeLabels.push({ x: a.x + a.w + 86, y: a.cy, text: e.label });
      continue;
    }
    const back = e.back || (opts.forceNormal && false);
    if (back) {
      const lx = Math.min(W - 18, laneBase + lane * 16);
      lane++;
      const pts = [[a.x + a.w, a.cy], [lx, a.cy], [lx, b.cy], [b.x + b.w + 3, b.cy]];
      const d = pathRound(pts, 8);
      edgePaths.push(`<path d="${d}" fill="none" stroke="#D9772B" stroke-width="1.8"${dash}${markerEnd}/>`);
      if (e.label) edgeLabels.push({ x: Math.min(lx - 12, 900), y: (a.cy + b.cy) / 2 + (lane - 1) * 14, text: e.label, anchor: 'end' });
      continue;
    }
    let d, lx, ly;
    const sameRow = Math.abs(a.cy - b.cy) < 4 && (a.mode === 'row' || a.mode === 'snake');
    if (sameRow) {
      const rightDir = b.cx > a.cx;
      const x1 = rightDir ? a.x + a.w : a.x, x2 = rightDir ? b.x : b.x + b.w;
      d = `M ${x1} ${a.cy} C ${x1 + (rightDir ? 10 : -10)} ${a.cy}, ${x2 - (rightDir ? 10 : -10)} ${b.cy}, ${x2} ${b.cy}`;
      lx = (x1 + x2) / 2; ly = a.cy - 12;
    } else if (a.mode === 'col' && b.mode === 'col') {
      const rightDir = b.x > a.x;
      const x1 = rightDir ? a.x + a.w : a.x, x2 = rightDir ? b.x : b.x + b.w;
      d = `M ${x1} ${a.cy} C ${x1 + (rightDir ? 26 : -26)} ${a.cy}, ${x2 - (rightDir ? 26 : -26)} ${b.cy}, ${x2} ${b.cy}`;
      lx = (x1 + x2) / 2; ly = Math.min(a.cy, b.cy) - 10;
    } else {
      // 行到行：下→上（或上→下）
      const down = b.cy > a.cy;
      const y1 = down ? a.y + a.h : a.y, y2 = down ? b.y : b.y + b.h;
      const midY = (y1 + y2) / 2;
      d = `M ${a.cx} ${y1} C ${a.cx} ${midY}, ${b.cx} ${midY}, ${b.cx} ${y2}`;
      lx = (a.cx + b.cx) / 2; ly = midY;
    }
    edgePaths.push(`<path d="${d}" fill="none" stroke="${stroke}" stroke-width="2" stroke-linecap="round"${dash}${markerEnd}${markerStart}/>`);
    if (e.label) {
      const pk = e.from + '>' + e.to;
      const tot = pairTotal[pk] || 1;
      const idx = pairSeen[pk] || 0; pairSeen[pk] = idx + 1;
      const off = tot > 1 ? (idx - (tot - 1) / 2) * 38 : 0;
      edgeLabels.push({ x: lx, y: ly + off, text: e.label });
    }
  }

  // 节点 SVG
  const nodeSvgs = [];
  for (const n of nodes) {
    if (n.x == null) continue;
    if (n.shape === 'start' || n.shape === 'end') {
      nodeSvgs.push(`<circle cx="${n.cx}" cy="${n.cy}" r="11" fill="${n.shape === 'start' ? '#D9772B' : '#FFFFFF'}" stroke="${n.shape === 'start' ? '#D9772B' : '#7D8BA1'}" stroke-width="2.2"/>`);
      if (n.shape === 'end') nodeSvgs.push(`<circle cx="${n.cx}" cy="${n.cy}" r="5" fill="#7D8BA1"/>`);
      continue;
    }
    const st = NODE_STYLE[n.style || 'plain'] || NODE_STYLE.plain;
    if (n.shape === 'decision' && n.style === 'plain') Object.assign(st, { fill: NODE_STYLE.warm.fill, stroke: NODE_STYLE.warm.stroke });
    if (n.shape === 'db' && n.style === 'plain') Object.assign(st, { fill: NODE_STYLE.cool.fill, stroke: NODE_STYLE.cool.stroke });
    const { tLines, sLines } = n.dims;
    const rx = n.shape === 'circle' ? Math.min(n.h / 2, 18) : (n.shape === 'state' ? 18 : 12);
    const totalH = tLines.length * LINE_T + (sLines.length ? 2 + sLines.length * LINE_S : 0);
    let ty = n.y + (n.h - totalH) / 2 + 15.5;
    const parts = [];
    parts.push(`<g filter="url(#soft)"><rect x="${n.x}" y="${n.y}" width="${n.w}" height="${n.h}" rx="${rx}" fill="${st.fill}" stroke="${st.stroke}" stroke-width="${n.shape === 'decision' ? 1.8 : 1.4}"/></g>`);
    tLines.forEach((l) => { parts.push(`<text x="${n.cx}" y="${ty}" text-anchor="middle" font-size="${TITLE_FS}" font-weight="700" fill="${INK}">${esc(l)}</text>`); ty += LINE_T; });
    if (sLines.length) ty += 2 - 4;
    sLines.forEach((l) => { parts.push(`<text x="${n.cx}" y="${ty - 2}" text-anchor="middle" font-size="${SUB_FS}" font-weight="500" fill="${SUB}">${esc(l)}</text>`); ty += LINE_S; });
    nodeSvgs.push(parts.join('\n'));
  }

  // 边标签（做一次简单的避让：避开节点框与已放置的标签）
  const labelSvgs = [];
  const lw = opts.labelMaxW || 150;
  const nodeRects = nodes.filter((n) => n.x != null).map((n) => ({ x: n.x, y: n.y, w: n.w, h: n.h }));
  const placedRects = [];
  const hitRect = (a, b) => a.x < b.x + b.w + 2 && a.x + a.w + 2 > b.x && a.y < b.y + b.h + 2 && a.y + a.h + 2 > b.y;
  for (const lb of edgeLabels) {
    const lines = wrapText(lb.text, lw, EL_FS);
    const wBox = Math.ceil(Math.max(...lines.map((l) => textW(l, EL_FS, false))) + 14);
    const hBox = Math.max(22, lines.length * (EL_FS + 3) + 6);
    const bx = lb.x - wBox / 2, by0 = lb.y - hBox / 2;
    const area = (a, b) => { const ix = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x); const iy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y); return ix > 0 && iy > 0 ? ix * iy : 0; };
    const cands = [];
    for (const dy of [0, -28, 28, -56, 56, -84, 84]) for (const dx of [0, wBox / 2 + 14, -(wBox / 2 + 14), wBox / 2 + 36, -(wBox / 2 + 36)]) cands.push([dx, dy, Math.abs(dx) + Math.abs(dy)]);
    cands.sort((a, b) => a[2] - b[2]);
    let best = { bx2: bx, by: by0, score: Infinity };
    for (const [dx, dy] of cands) {
      const test = { x: bx + dx, y: by0 + dy, w: wBox, h: hBox };
      if (test.x < 24 || test.x + wBox > W - 24 || test.y < head.bottom + 4 || test.y + hBox > 4000) continue;
      let sc = 0;
      for (const n of nodeRects) sc += area(test, n) * 4;
      for (const q of placedRects) sc += area(test, q) * 8;
      if (sc < best.score) best = { bx2: bx + dx, by: by0 + dy, score: sc };
      if (sc === 0) break;
    }
    const bx2 = best.bx2, by = best.by;
    placedRects.push({ x: bx2, y: by, w: wBox, h: hBox });
    const p = pill({ cx: bx2 + wBox / 2, cy: by + hBox / 2, text: lines.join('\n'), fs: EL_FS, fill: '#FFFFFF', stroke: '#E5DED1', color: SUB, bold: 500, padX: 7, maxW: lw + 20 });
    labelSvgs.push(`<g opacity="0.97">${p.svg}</g>`);
  }

  // 子图
  const groupSvgs = [];
  for (const g of groupBoxes) {
    const st = NODE_STYLE[g.style && g.style !== 'plain' ? g.style : 'plain'];
    const fill = g.style && g.style !== 'plain' ? st.fill : part.bg;
    const stroke = g.style && g.style !== 'plain' ? st.stroke : part.border;
    groupSvgs.push(`<rect x="${g.x}" y="${g.y}" width="${g.w}" height="${g.h}" rx="14" fill="${fill}" fill-opacity="0.55" stroke="${stroke}" stroke-width="1.4" stroke-dasharray="5 4"/>`);
    groupSvgs.push(`<text x="${g.x + 10}" y="${g.y + 16}" font-size="12.5" font-weight="700" fill="${part.accent}">${esc(g.title)}</text>`);
  }

  // 内容底部
  let contentBottom = 0;
  for (const n of nodes) if (n.x != null) contentBottom = Math.max(contentBottom, n.y + n.h);
  for (const g of groupBoxes) contentBottom = Math.max(contentBottom, g.y + g.h);
  for (const lb of edgeLabels) contentBottom = Math.max(contentBottom, lb.y + 16);
  const footerY = Math.max(contentBottom + 26, head.bottom + 160);
  const height = footerY + 42;
  const desc = `${title}${subtitle ? '：' + subtitle : ''}（章节知识图解）`;
  const body = [
    head.svg,
    ...groupSvgs,
    ...edgePaths,
    ...nodeSvgs,
    ...labelSvgs,
    footer(footerY, isGuide ? `Ch${entry.chapter} 本章导览` : `Ch${entry.chapter} 图解`),
  ].join('\n');
  return svgDoc({ height, title, desc, body });
}

// ---------- 主流程 ----------
fs.mkdirSync('assets/images/guides', { recursive: true });
fs.mkdirSync('assets/images/diagrams', { recursive: true });

let done = 0;
const summary = [];
for (const entry of entries) {
  if (entry.kind === 'flow') {
    const graph = parseFlow(entry.source);
    const svg = renderFlow(entry, graph, { ...(BODY_META[entry.index]?.opts || {}) });
    const out = entry.isGuide
      ? `assets/images/guides/ch${String(entry.chapter).padStart(2, '0')}-guide.svg`
      : `assets/images/diagrams/${BODY_META[entry.index].slug}.svg`;
    fs.writeFileSync(out, svg, 'utf8');
    done++;
    if (!entry.isGuide && !BODY_META[entry.index]) console.warn('缺少 BODY_META', entry.index);
    summary.push([entry.index, out]);
  } else if (entry.kind === 'state') {
    // 状态图暂时也走 flow 渲染（TD）；特殊排版在 opts 中覆盖
    const graph = parseState(entry.source);
    const opts = { dir: (BODY_META[entry.index]?.dir) || 'TD', noSnake: true, rowGap: 66, labelMaxW: 112, gap: 34, ...(BODY_META[entry.index]?.opts || {}) };
    const svg = renderFlow(entry, graph, opts);
    const out = `assets/images/diagrams/${BODY_META[entry.index].slug}.svg`;
    fs.writeFileSync(out, svg, 'utf8');
    done++;
    summary.push([entry.index, out]);
  }
}
console.log(`flow/state 生成完成：${done} 张`);