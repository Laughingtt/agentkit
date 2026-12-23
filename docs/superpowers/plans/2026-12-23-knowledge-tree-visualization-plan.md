# 知识树重构与抽象概念图解 实施计划

> **For agentic workers:** 按任务顺序执行；每个任务结束后做对应验证。步骤使用 `- [ ]` 跟踪。

**Goal:** 把线性“知识树”改为真正的树形 SVG，给优化器/注意力/规划补图解，并开启 VitePress 公式渲染。

**Architecture:** 用 `tools/gen_knowledge_tree.mjs` 生成 1000px 宽的树形 SVG（根 → 7 Part → 42 章 → 概念叶子）；新增三张 1280×720 说明性 SVG；配置 `markdown.math: true` 并安装 `markdown-it-mathjax3`；同步 README / Ch1 / Ch34 / Part 0 / Ch2 / Ch3 / Ch12 / Ch24。

**Tech Stack:** 静态 SVG、Node.js 生成脚本、VitePress 1.6 + markdown-it-mathjax3。

**Spec:** `docs/superpowers/specs/2026-12-23-knowledge-tree-visualization-design.md`

## Global Constraints

- 正文中文、术语首次出现遵循 CLAUDE.md 约定；SVG 沿用 `assets/images/01–14` 的配色与字体栈。
- 新 SVG 编号 15–18；旧 14 张页脚 `/ 14` → `/ 18`。
- 不修改章节编号、既有 mermaid 图结构（除替换知识树那张外）。
- 所有图片带 alt 文本与图注。

## Review Focus

- 知识树叶子文字是否超出画布/重叠（脚本断言宽度）。
- 公式内中文 `\text{...}`、`\binom`、`\underbrace`、`\|` 能否被 MathJax 正确渲染。
- 公式块在窄栏不裁切（CSS overflow）。
- 图片相对路径在根目录 README 与章节 Markdown 中都有效。
- 替换知识树后，Ch1“你现在的坐标”等描述与新图一致。

---

### Task 1: 开启 VitePress 数学渲染

**Files:**
- Modify: `.vitepress/config.mts`（`markdown` 配置）
- Modify: `.vitepress/theme/custom.css`
- Modify: `package.json` / `package-lock.json`（已安装 `markdown-it-mathjax3@^4.3.2`）

- [ ] **Step 1:** 在 `.vitepress/config.mts` 的 `markdown` 中加入 `math: true`。
- [ ] **Step 2:** 在 `custom.css` 增加块级公式横向滚动规则：
  `.vp-doc mjx-container[jax="SVG"][display="true"] { overflow-x: auto; overflow-y: hidden; max-width: 100%; }`
- [ ] **Step 3:** 先跑一次 `npm run build`（或等全部完成后跑），确认无报错、构建 HTML 含 `mjx-container`。

### Task 2: 知识树生成脚本与 SVG

**Files:**
- Create: `tools/gen_knowledge_tree.mjs`
- Create: `assets/images/15-knowledge-tree.svg`

**Interfaces:**
- `DATA`：7 个 Part，每个 Part 含 `id/title/question/color/bg/chapters`；每章含 `num/short/leaves`。
- 运行 `node tools/gen_knowledge_tree.mjs` 输出 SVG 到 `assets/images/15-knowledge-tree.svg`，并打印总高度与每行叶子宽度检查。

- [ ] **Step 1:** 写生成脚本：画布宽 1000，标题区、根节点、左侧主干、7 个 Part 卡片、章节节点、叶子标签、Ch1 高亮与“起点”标签、页脚 `15 / 18`。
- [ ] **Step 2:** 运行脚本，检查所有叶子总宽不超过叶子区宽度（Ch1 行留出“起点”标签空间）。
- [ ] **Step 3:** 用 jsdom/XML 解析确认 SVG 合法，`viewBox` 与 `height` 正确。

### Task 3: 文档替换与联动

**Files:**
- Modify: `README.md`
- Modify: `part-1-大模型基础/ch01-ai-ml-dl-概览.md`
- Modify: `part-0-读前须知/README.md`
- Modify: `part-6-工业落地/ch34-真实案例与全书小结.md`

- [ ] **Step 1:** README 替换 mermaid 知识树为 `![全书知识树…](assets/images/15-knowledge-tree.svg)` + 图注 + 树的层次说明；更新“读图方法”；`14-reading-map.svg` 明确标为学习路线图。
- [ ] **Step 2:** Ch1 §1.0 同样替换为 `../assets/images/15-knowledge-tree.svg`，更新文字说明与“你现在的坐标”。
- [ ] **Step 3:** part-0 第 5 行更新描述。
- [ ] **Step 4:** Ch34 §34.5 插入知识树 SVG 与一句说明。

### Task 4: 优化器图解（16）

**Files:**
- Create: `assets/images/16-optimizer.svg`
- Modify: `part-1-大模型基础/ch02-神经网络与深度学习.md` §2.5

- [ ] **Step 1:** 画 1280×720 图解：训练四步条、损失山谷、SGD/Adam/AdamW 三卡、底部三句话总结、页脚 `16 / 18`。
- [ ] **Step 2:** 在 §2.5 AdamW 段落后插入图片 + 图注（前一句引导“看图建立画面”）。

### Task 5: 注意力图解（17）

**Files:**
- Create: `assets/images/17-attention.svg`
- Modify: `part-1-大模型基础/ch03-transformer与注意力.md` §3.3

- [ ] **Step 1:** 画 1280×720 图解：「他」对四个 token 打分 → softmax 百分比条 → 按比例混合 V；右侧三步、底部公式 `softmax(Q·Kᵀ/√d_k)·V` 与图书馆类比；页脚 `17 / 18`。
- [ ] **Step 2:** 在 §3.3 公式讲解后插入图片 + 图注（数值与正文手算例子一致：打分 1.0/0.0/0.5/0.2，比例 41%/15%/25%/19%）。

### Task 6: 规划图解（18）

**Files:**
- Create: `assets/images/18-planning.svg`
- Modify: `part-3-agent原理/ch12-三大范式.md` §12.3.1
- Modify: `part-5-agent功能实现/ch24-记忆与规划.md` §24.8

- [ ] **Step 1:** 画 1280×720 图解：目标卡、计划器（三步清单）、执行器（第 2 步返回空值）、信号层判“结果无效” → 重规划换备用源 → 第 2 步成功 → 结论；底部 ReAct vs Plan-and-Execute 对照；页脚 `18 / 18`。
- [ ] **Step 2:** 在 Ch12 三个角色 mermaid 与解读段之后插入图片 + 图注。
- [ ] **Step 3:** Ch24 §24.8 末尾补一句“三个角色的直观图见 Ch12 图解 18”。

### Task 7: 统一页脚与整体验证

**Files:**
- Modify: `assets/images/01–14` 页脚 `/ 14` → `/ 18`

- [ ] **Step 1:** 批量替换旧 14 张 SVG 页脚总数为 `/ 18`，确认每张只改页脚文字。
- [ ] **Step 2:** `node tools/gen_knowledge_tree.mjs` 重新生成并校验 SVG 合法。
- [ ] **Step 3:** `npm run build` 通过；扫描构建产物：无 `data-mjx-error`、无残留裸 `$` 公式、关键页面含 `mjx-container`。
- [ ] **Step 4:** `node tools/mermaid-check.mjs` 通过。
- [ ] **Step 5:** 检查图片相对路径与引用文件都存在。