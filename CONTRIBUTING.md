# 参与贡献与本地构建

本页写给想参与维护或本地构建本书的人；普通读者可以跳过，直接读 [README](README.md) 或 [读前须知](part-0-读前须知/README.md)。

## 仓库结构

- `CLAUDE.md`：写作规范与项目宪法
- `part-0-读前须知/`：零基础读前预备知识（终端、文件、JSON、HTTP/API、Python/venv、demo 怎么跑）
- `part-N-.../`：第 N 个 Part 的章节文件（Part 1–6 主线）
- `part-7-实战与进阶/`：Part 7 章节（Ch35–Ch42：部署与运行可靠性、mini coding agent、调试、评测等）
- `code/part-N/`：第 N 个 Part 的示例代码
- `code/part-7/`：Part 7 各章独立 demo
- `code/mini-coding-agent/`：Ch36 配套的 mini coding agent 综合项目（默认离线可跑，可选接真实模型）
- `tools/`：生成导览 SVG、检查 Mermaid、批量运行 demo 等维护脚本
- `docs/superpowers/specs/`：设计 spec
- `docs/superpowers/plans/`：实现 plan
- `assets/images/`：全书插图（SVG）

## 本地构建与预览

依赖 Node.js 24（`^22.13.0 || >=24.0.0`）。

```bash
npm ci          # 首次或依赖锁文件变更后安装依赖
npm run build   # 构建静态站点（含死链与 Mermaid 校验），输出到 .vitepress/dist
npm run preview # 本地预览构建产物，访问 http://localhost:4173/
```

写作时可改用 `npm run dev` 启动热更新开发服务器（默认 5173 端口），改动 Markdown 即时生效。

## 导出完整 PDF

```bash
npm run export:pdf
```

导出使用 `vitepress-export-pdf`（Node + Puppeteer/Chromium），产物为 `dist-pdf/agentkit.pdf`，带书签目录。HTML 正文使用随项目打包的 `@fontsource/noto-sans-sc`；SVG 图片作为独立文档渲染，Linux 环境还需要系统安装 `Noto Sans CJK SC`，`npm run export:pdf` 会自动检查并安装缺失字体。首次安装后如无浏览器，可执行 `npx puppeteer browsers install chrome`。

## 当前进度

- ✅ Part 1–6 spec 与 plan
- ✅ Part 1–6 章节写作（Ch1–Ch34 全部完稿）
- ✅ 新增 Part 7 实战与进阶（Ch35–Ch42）及其配套 `code/part-7/`、`code/mini-coding-agent/`
- ✅ Part 1–6 每个章节/模块都有可直接运行的 demo（`code/part-1` 至 `code/part-6`，`python3 tools/run_demos.py` 一键验证）
- ✅ Part 7 的 `code/part-7/` 与 `code/mini-coding-agent/` 已完成
- ✅ 正文中 harness / coding agent 的实现表述已对照 Pi 1.10.0 开源实现核对
- ✅ 正文中的示例路径、行数与运行说明已与 `code/` 同步
- ✅ Part 1–6 全书外链核查
- 🚧 出版排版与最终校样

## 各章速查（维护参考）

| 章 | 标题 | 读它回答什么问题 |
|---|---|---|
| Ch1-5 | 大模型基础 | 模型是怎么被造出来的？它到底在算什么？ |
| Ch6-10 | 大模型与 Agent 的演进 | Agent 这个想法从哪来？协议为什么长成今天这样？ |
| Ch11-16 | Agent 原理 | Agent 由哪些零件组成？它们怎么配合？ |
| Ch17-22 | Harness 工程 | 零件装到生产环境，外面为什么要包一层壳？ |
| Ch23-28 | Agent 功能实现 | 怎么亲手把工具、检索、记忆、协作、协议写出来？ |
| Ch29-34 | 工业落地 | 怎么在生产环境里把它管住、看清、算得过来账？ |
| Ch35-42 | 实战与进阶 | 怎么把它部署稳、做成 mini coding agent、调好、评准？ |

## 写作规范

见仓库根目录的 `CLAUDE.md`（写作规范与项目宪法）。
