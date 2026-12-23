# examples 说明

- `workspace/`：演示用的小型示例工作区，故意包含一个可通过测试发现的 bug。
- `task.json`：默认任务的说明和验收标准。`eval.py` 读取它检查：
  - `calculator.py` 里出现了 `return a + b`；
  - 不再出现 `return a - b`；
  - `python3 test_calculator.py` 成功退出（退出码 0）。

不要直接修改 `workspace/` 来“提前修好”，否则 `run_demo.py` 复制出来的演示会失去对比意义。想练习可以在自己的临时目录复制一份再改。
