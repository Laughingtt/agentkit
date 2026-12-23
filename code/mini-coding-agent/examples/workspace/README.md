# 示例工作区

这是 `examples/workspace/`，一个故意带 bug 的小项目：

- `calculator.py`：`add(a, b)` 现在错误地返回 `a - b`，正确行为应为 `a + b`。
- `test_calculator.py`：用 Python 标准库 `unittest` 写的测试。

直接运行测试（在未修复时会失败）：

```bash
cd examples/workspace
python3 test_calculator.py
```

`run_demo.py` 会把这个目录复制到临时目录再操作，所以这里保持“修好之前”的状态。
