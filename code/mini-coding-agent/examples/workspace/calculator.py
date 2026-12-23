"""一个故意带 bug 的小计算器，用来演示 mini coding agent 如何修复代码。"""


def add(a, b):
    """返回两个数的和。"""
    # BUG: 这里把加法写成了减法，测试会失败。
    return a - b


def multiply(a, b):
    """返回两个数的乘积。"""
    return a * b
