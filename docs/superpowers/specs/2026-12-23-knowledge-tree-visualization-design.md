# 知识树重构与抽象概念图解 — 设计文档

> 日期：2026-12-23
> 用户要求：（1）知识树不要画成一条直线，改成真正的树形（根 → 层级 → 章 → 概念叶子），尽量用 SVG；（2）优化器、规划这类抽象概念配 SVG 图解；（3）修复公式展示不全。

## 一、问题与目标

**现状问题**

1. `README.md` 与 `part-1-大模型基础/ch01-ai-ml-dl-概览.md` §1.0 的“全书知识树”是 mermaid 图：每个 Part 内部 `C1 --> C2 --> … --> C5` 连成直线，7 个 Part 又首尾相接，整体是一条蛇形线，没有“根→分支→叶子”的层次。
2. VitePress 配置 `.vitepress/config.mts` 没有开启数学渲染（`markdown.math` 未设置，且未安装 `markdown-it-mathjax3`）。站点里所有 `$...$` / `$$...$$` 都被当作普通文本，`_` 还会被 Markdown 当成斜体，公式显示残缺。
3. Ch2 §2.5 优化器、Ch3 §3.3 注意力、Ch12 §12.3 规划等抽象概念只有文字与 mermaid，缺少像 `assets/images/01–14` 那样的说明性 SVG。

**目标**

- 用一张真正的树形 SVG（`assets/images/15-knowledge-tree.svg`）替换线性知识树，结构为：根（AI · Agent 知识）→ 7 个知识层级（Part 1–7）→ 42 个章节节点 → 每章 3–5 个概念叶子（如优化器、注意力、规划、沙箱）。
- 为优化器（Ch2）、注意力（Ch3）、规划（Ch12）各新增一张 1280×720 说明性 SVG，沿用 `01–14` 的视觉规范（米色底 `#F7F3EA`、深蓝标题 `#17324D`、蓝/紫/绿/橙配色）。
- 开启 VitePress 数学渲染，构建后全站公式完整显示。

## 二、方案选择

| 方案 | 取舍 | 结论 |
|---|---|---|
| mermaid 树 | 难做出 42 章 + 叶子级别的清晰分层；GitHub/VitePress 渲染宽度不可控 | 不采用 |
| 交互式 HTML 树 | 需要 JS，GitHub README 不渲染，书稿静态页面不便 | 不采用 |
| **静态树形 SVG + 生成脚本** | GitHub/VitePress 都能显示，可精确控制层级、颜色与可读性；生成脚本便于后续维护 | **采用** |

- 画布 1000px 宽（比 1280 窄，缩放到正文栏后字号仍可读），竖向展开，高度由内容自动计算。
- 用 `tools/gen_knowledge_tree.mjs` 统一生成 SVG，数据（Part / 章 / 叶子）写在脚本里，避免手写坐标出错。
- 新图解编号 15–18；现有 14 张 SVG 页脚总数由 `/ 14` 更新为 `/ 18`。

## 三、具体设计

### 3.1 知识树 SVG（15）

- 顶部：标题“全书知识树：从模型到 Agent 的 7 层 42 章”、说明“从根往下读：根 → 知识层级 → 章节 → 概念叶子”。
- 根节点：`AI · Agent 知识树`，副标题“Agent 原理及实践 · 7 层 · 42 章”。
- 左侧主干竖线连到 7 个 Part 卡片；每个 Part 卡片内左侧章节脊线连到各章节点；章节点右侧用细线连到概念叶子小标签。
- Ch1 行高亮（黄色底 + “起点”橙色标签），呼应“你现在在这里”。
- 页脚：图解 15 / 18。

### 3.2 说明性 SVG（16–18）

- **16-optimizer.svg（Ch2 §2.5）**：训练四步条（前向→损失→反向传播→优化器更新，高亮优化器）、损失山谷图（梯度=方向，学习率=步幅）、SGD / Adam / AdamW 三张对照卡（Adam 两本账、AdamW 解耦权重衰减）。
- **17-attention.svg（Ch3 §3.3）**：用「小明借了小王的书，他说下周还」的「他」演示三步——打分、softmax 成比例、按 V 加权混合；右侧三步说明 + 底部公式与图书馆类比。
- **18-planning.svg（Ch12 §12.3.1）**：用“比较两家云厂商月价”演示计划器 / 执行器 / 信号层三个角色；B 家返回空值 → 结果无效信号 → 重规划换备用源；底部对比 ReAct（边走边想）与 Plan-and-Execute（先出清单再执行）。

### 3.3 公式渲染

- `package.json` 增加 devDependency `markdown-it-mathjax3@^4.3.2`（VitePress 官方内置 math 支持所需）。
- `.vitepress/config.mts` 的 `markdown` 增加 `math: true`。
- `.vitepress/theme/custom.css` 给块级公式加横向滚动保护，避免窄屏裁切。
- 构建后检查：HTML 中存在 `mjx-container`；无 MathJax 报错；无残留 `$...$`。

### 3.4 文档联动

- `README.md`：用知识树 SVG 替换 mermaid 线性图；更新“读图方法”；把 `14-reading-map.svg` 明确标为“按顺序读的学习路线图”。
- `part-1-大模型基础/ch01-ai-ml-dl-概览.md` §1.0：同上替换，保留“你现在的坐标”。
- `part-0-读前须知/README.md`：第 5 行说明更新为树形图。
- `part-6-工业落地/ch34-真实案例与全书小结.md` §34.5：补充知识树 SVG 作为回查入口。
- Ch2/Ch3/Ch12 在对应位置嵌入新 SVG + 图注；Ch24 §24.8 补一句指向 Ch12 规划图解。

## 四、验证方式

1. `node tools/gen_knowledge_tree.mjs` 成功生成 `assets/images/15-knowledge-tree.svg`，无文本溢出（脚本内断言叶子宽度）。
2. 新 SVG 均为合法 XML，`viewBox` 尺寸正确。
3. `npm run build` 成功；构建页面包含 MathJax 容器，无 `data-mjx-error`，无残留裸 `$` 公式。
4. 抽查 Ch1/Ch2/Ch3/Ch12/README 的 HTML：图片路径有效、公式渲染为 `<mjx-container>`。
5. `node tools/mermaid-check.mjs` 仍通过。