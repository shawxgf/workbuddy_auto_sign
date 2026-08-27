# -*- coding: utf-8 -*-
"""
capture_template.py - 快速捕获模板图片的辅助脚本

用途：当需要新增或更新模板图片（如 4_checked.png）时使用。
功能：
  - 鼠标拖拽选择屏幕区域
  - 实时预览
  - 自动添加 .png 后缀
  - 保存到当前目录

用法：
  python capture_template.py
  python capture_template.py --name 4_checked.png
  python capture_template.py --name my_template --no-suffix
"""

import argparse
import sys
from pathlib import Path

import pyautogui

BASE_DIR = Path(__file__).resolve().parent


def capture_region(output_path: Path) -> bool:
    """交互式捕获一个屏幕区域"""
    print("=" * 60)
    print("📷 区域捕获工具")
    print("=" * 60)
    print("操作步骤：")
    print("  1) 把要捕获的元素（按钮/文字/图标）放到屏幕任意位置")
    print("  2) 按 Enter 记录起点（左上角）")
    print("  3) 移动鼠标到区域右下角")
    print("  4) 按 Enter 记录终点")
    print()

    try:
        input("👉 将鼠标移到区域左上角，按 Enter 继续...")
    except (EOFError, KeyboardInterrupt):
        return False
    x1, y1 = pyautogui.position()
    print(f"   起点: ({x1}, {y1})")

    try:
        input("👉 移动鼠标到区域右下角，按 Enter 完成...")
    except (EOFError, KeyboardInterrupt):
        return False
    x2, y2 = pyautogui.position()
    print(f"   终点: ({x2}, {y2})")

    if x2 <= x1 or y2 <= y1:
        print("❌ 区域无效（左上必须在右下左上方）")
        return False

    x1, x2 = sorted([x1, x2])
    y1, y2 = sorted([y1, y2])
    w, h = x2 - x1, y2 - y1
    print(f"📐 区域尺寸: {w}x{h}")

    img = pyautogui.screenshot(region=(x1, y1, w, h))
    img.save(output_path)
    print(f"✅ 已保存到: {output_path}")
    print(f"   文件大小: {output_path.stat().st_size} bytes")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="快速捕获屏幕区域为模板图片",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--name",
        default=None,
        help="输出文件名（默认 4_checked.png），不含路径",
    )
    parser.add_argument(
        "--no-suffix",
        action="store_true",
        help="不要自动加 .png 后缀",
    )
    args = parser.parse_args()

    name = args.name or "4_checked.png"
    if not args.no_suffix and not name.lower().endswith(".png"):
        name += ".png"

    output_path = BASE_DIR / name
    if output_path.exists():
        try:
            ans = input(f"⚠ {output_path.name} 已存在，覆盖？(y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return 1
        if ans != "y":
            print("已取消")
            return 0

    if capture_region(output_path):
        print()
        print("💡 提示：捕获完成后，运行 sign_in.py --test-templates 测试匹配效果")
        return 0
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[中止] 用户中断")
        sys.exit(2)
