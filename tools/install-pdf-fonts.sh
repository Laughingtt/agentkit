#!/usr/bin/env bash
# 确保系统有可供 SVG 渲染的中文字体（Noto Sans CJK SC）。
# 仅 Linux/fontconfig 环境需要；macOS/Windows 通常已有中文字体，脚本会自动跳过。

set -euo pipefail

if ! command -v fc-list >/dev/null 2>&1 || ! command -v fc-cache >/dev/null 2>&1; then
  echo "fontconfig not available; skip PDF font installation"
  exit 0
fi

if fc-list :lang=zh family 2>/dev/null | grep -q "Noto Sans CJK SC"; then
  echo "Noto Sans CJK SC already installed"
  exit 0
fi

tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

echo "Installing Noto Sans CJK SC for SVG rendering in PDF..."
npm pack @fontpkg/noto-sans-cjk-sc --silent --pack-destination "$tmp_dir" >/dev/null
tar -xzf "$tmp_dir"/*.tgz -C "$tmp_dir"

font_dir="$HOME/.local/share/fonts"
mkdir -p "$font_dir"
cp "$tmp_dir/package/NotoSansCJKsc-Regular.otf" "$font_dir/"
cp "$tmp_dir/package/NotoSansCJKsc-Bold.otf" "$font_dir/"
fc-cache -f >/dev/null 2>&1

echo "Installed Noto Sans CJK SC to $font_dir"