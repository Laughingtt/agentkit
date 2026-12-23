// 一次性把全书 101 个 mermaid 块替换为对应 SVG 图片，并插入新增概念图。
// 依赖：tools/mermaid-source.json、assets/images/{guides,diagrams,concepts} 下已生成的 svg。
// runnable: yes
// 用法：node tools/replace_mermaid.mjs

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { BODY_META } from './diagram-meta.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);
const entries = JSON.parse(fs.readFileSync('tools/mermaid-source.json', 'utf8'));

// 1) 替换所有 mermaid 块
const byFile = new Map();
for (const e of entries) {
  if (!byFile.has(e.file)) byFile.set(e.file, []);
  byFile.get(e.file).push(e);
}
let replaced = 0;
for (const [file, list] of byFile) {
  const lines = fs.readFileSync(file, 'utf8').split('\n');
  const out = [];
  let k = 0;
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].trim() === '```mermaid' && k < list.length) {
      const e = list[k++];
      let j = i + 1;
      while (j < lines.length && lines[j].trim() !== '```') j++;
      const meta = BODY_META[e.index];
      let rel, alt, cap;
      if (e.isGuide) {
        rel = `../assets/images/guides/ch${String(e.chapter).padStart(2, '0')}-guide.svg`;
        alt = `Ch${e.chapter} ${e.chapterTitle} 本章导览`;
        cap = `*图：Ch${e.chapter} 本章导览。*`;
      } else {
        rel = `../assets/images/diagrams/${meta.slug}.svg`;
        alt = meta.title;
        cap = `*图：${meta.title}。*`;
      }
      out.push(`![${alt}](${rel})`, '', cap);
      i = j;
      replaced++;
      continue;
    }
    out.push(lines[i]);
  }
  if (k !== list.length) console.warn(`数量不符 ${file}: 替换 ${k} / 清单 ${list.length}`);
  fs.writeFileSync(file, out.join('\n'), 'utf8');
}
console.log('已替换 mermaid 块:', replaced);

// 2) 插入新增概念图（锚点替换）
function replaceRange(file, startAnchor, endAnchor, replacement) {
  let s = fs.readFileSync(file, 'utf8');
  const a = s.indexOf(startAnchor);
  if (a < 0) { console.warn('找不到起点:', file, startAnchor.slice(0, 30)); return; }
  const b = endAnchor ? s.indexOf(endAnchor, a) : -1;
  if (endAnchor && b < 0) { console.warn('找不到终点:', file, endAnchor.slice(0, 30)); return; }
  s = s.slice(0, a) + replacement + (endAnchor ? s.slice(b) : s.slice(a + startAnchor.length));
  fs.writeFileSync(file, s, 'utf8');
}
function insertAfter(file, anchor, block) {
  let s = fs.readFileSync(file, 'utf8');
  const a = s.indexOf(anchor);
  if (a < 0) { console.warn('找不到锚点:', file, anchor.slice(0, 40)); return; }
  const pos = a + anchor.length;
  s = s.slice(0, pos) + '\n\n' + block + s.slice(pos);
  fs.writeFileSync(file, s, 'utf8');
}
const img = (rel, alt, cap) => `![${alt}](${rel})\n\n${cap}`;

// Ch2
insertAfter('part-1-大模型基础/ch02-神经网络与深度学习.md',
  '本章配套代码 `train_mlp.py` 用的就是这个结构。',
  img('../assets/images/concepts/ch02-neuron.svg', '神经元：加权求和、加偏置、过激活函数；多层堆叠成 MLP', '*图：一个神经元 = 加权求和 + 偏置 + 非线性激活；把多个神经元排成层，就是多层感知机（MLP）。*'));
insertAfter('part-1-大模型基础/ch02-神经网络与深度学习.md',
  '后面 Ch4 会看到，LLM 在每个位置上预测下一个 token，本质上就是一个词表（模型认识的所有 token 清单）大小（几万到十几万）的多分类任务，输出层用的就是 Softmax。',
  img('../assets/images/concepts/ch02-activation.svg', '激活函数：ReLU、GELU 与 Softmax 的形状与区别', '*图：三种常见激活函数——ReLU 一刀切、GELU 平滑过渡、Softmax 把分数变成概率。*'));
// 反向传播：替换 ASCII 示意块
{
  const f = 'part-1-大模型基础/ch02-神经网络与深度学习.md';
  const s = fs.readFileSync(f, 'utf8');
  const a = s.indexOf('同一个输入走两趟，方向相反：');
  const start = s.indexOf('```text', a);
  const end = s.indexOf('```', start + 7) + 3;
  if (a >= 0 && start >= 0) {
    const rep = '同一个输入走两趟，方向相反（下面这张图把前向与反向画在一起）：\n\n' +
      img('../assets/images/concepts/ch02-backprop.svg', '反向传播：前向与反向方向相反，梯度指上坡，我们朝反方向下山', '*图：前向算预测与损失，反向用链式法则把梯度一层层传回去；梯度指上坡，更新参数时朝反方向走——这就是减号的来历。*');
    fs.writeFileSync(f, s.slice(0, a) + rep + s.slice(end), 'utf8');
  } else console.warn('ch02 backprop block not found');
}
insertAfter('part-1-大模型基础/ch02-神经网络与深度学习.md',
  '简单记法：**连续值用 MSE，离散分类用交叉熵**。LLM 的语言模型头也是分类——从词表里挑下一个 token，所以训练时用的就是交叉熵（具体细节见 Ch4）。',
  img('../assets/images/concepts/ch02-loss.svg', '损失函数：MSE 与交叉熵', '*图：连续值回归用 MSE（误差平方后取平均），离散分类用交叉熵（看正确答案的概率）。*'));
insertAfter('part-1-大模型基础/ch02-神经网络与深度学习.md',
  '简单记法：**Dropout 管结构（神经元要不要参与），Weight Decay 管参数（参数不要太大）**。',
  img('../assets/images/concepts/ch02-regularization.svg', '正则化：过拟合、Dropout 与 Weight Decay', '*图：过拟合是“背答案”；Dropout 随机关掉神经元，Weight Decay 把权重往 0 拉。*'));
insertAfter('part-1-大模型基础/ch02-神经网络与深度学习.md',
  '注意这里的"前后"是相对于**整个子层**说的，不是层内的某一步（这一点很容易记岔，Ch3 §3.6 会给出块子长什么样）。',
  img('../assets/images/concepts/ch02-normalization.svg', '归一化：BatchNorm 按列、LayerNorm 按行', '*图：同一张 2×3 的激活值表——BatchNorm 按列（跨样本）算，LayerNorm 按行（同一样本）算。*'));

// Ch4
{
  const f = 'part-1-大模型基础/ch04-预训练与微调.md';
  // 分词器：替换 Hello world 文本块
  const s = fs.readFileSync(f, 'utf8');
  const a = s.indexOf('原文 "Hello world"');
  const start = s.lastIndexOf('```text', a);
  const end = s.indexOf('```', a) + 3;
  if (a >= 0 && start >= 0 && end > 0) {
    const rep = img('../assets/images/concepts/ch04-tokenizer.svg', '分词器：按字、按词、按子词切分，以及文字到 token 编号', '*图：三种切分粒度与子词方案；模型看到的是一串整数编号。*');
    fs.writeFileSync(f, s.slice(0, start) + rep + s.slice(end), 'utf8');
  } else console.warn('ch4 tokenizer block not found');
}
insertAfter('part-1-大模型基础/ch04-预训练与微调.md',
  '另一条是 **SentencePiece**，它直接把整句当成字符流，不依赖空格。',
  img('../assets/images/concepts/ch04-bpe.svg', 'BPE 合并过程与字节级 BPE / SentencePiece', '*图：BPE 从最常见的相邻符号开始合并；字节级 BPE 和 SentencePiece 让中文也不需要空格。*'));
insertAfter('part-1-大模型基础/ch04-预训练与微调.md',
  'Scaling Law 没被推翻，只是"最优点"要把训练和推理成本一起算。',
  img('../assets/images/concepts/ch04-scaling-law.svg', '缩放定律：幂律曲线与参数、token 的 1:20 配比', '*图：双对数坐标上损失随规模按固定比例下降；模型和数据要匹配（约 1:20）。*'));
insertAfter('part-1-大模型基础/ch04-预训练与微调.md',
  '**数据多样性比数据量更重要**。业界经验：5 万条高质量指令数据足以让 base 模型变成"可对话"的助手；再多靠 RLHF/DPO 继续打磨（详见 Ch5）。',
  img('../assets/images/concepts/ch04-sft.svg', 'SFT 监督微调：base 模型只会接话，SFT 用问答对教它听指令', '*图：SFT 用（指令，回答）对训练，让模型学会“看到指令 → 给出回答”。*'));
insertAfter('part-1-大模型基础/ch04-预训练与微调.md',
  '**简单记法**：**LoRA 冻结主权重，只训练旁路的小矩阵；QLoRA 把主权重再量化到 4-bit**。',
  img('../assets/images/concepts/ch04-lora.svg', 'LoRA：冻结主权重，训练两条低秩旁路矩阵', '*图：W 冻住不动，只训练 A、B 两个窄矩阵；参数量降到约 0.4%，推理时可合并回 W。*'));
{
  const f = 'part-1-大模型基础/ch04-预训练与微调.md';
  const s = fs.readFileSync(f, 'utf8');
  const a = s.indexOf('SFT 数据 100%：');
  const start = s.lastIndexOf('```text', a);
  const end = s.indexOf('```', a) + 3;
  if (a >= 0 && start >= 0 && end > 0) {
    const rep = img('../assets/images/concepts/ch04-forgetting.svg', '灾难性遗忘：只学新数据会忘旧能力，混入预训练语料可缓解', '*图：SFT 数据 100% 时旧能力掉得快；掺 10–30% 预训练语料就像边学新边复习旧。*');
    fs.writeFileSync(f, s.slice(0, start) + rep + s.slice(end), 'utf8');
  } else console.warn('ch4 forgetting block not found');
}
// Ch5 DPO
insertAfter('part-1-大模型基础/ch05-rlhf与对齐.md',
  '**2024 年以后，DPO 及其变体成为开源社区常用的一类对齐方法**；同时推理模型也大量使用 GRPO/规则奖励等路线，不能简单说“大多数都首选 DPO”。',
  img('../assets/images/concepts/ch05-dpo.svg', 'DPO 与 RLHF/PPO 的流程对比', '*图：PPO 要额外训奖励模型再做强化学习；DPO 直接用偏好对 (A 好, B 差) 优化语言模型。*'));

console.log('概念图插入完成。');
