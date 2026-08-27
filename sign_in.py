# -*- coding: utf-8 -*-
"""
WorkBuddy 自动签到脚本（优化版）

主要改进：
  1. 配置化（config.json），所有参数外部可调
  2. 灰度匹配，速度更快、抗轻微颜色变化
  3. 「已签到」去重：4_checked.png 存在时优先识别，跳过重复操作
  4. 静默后台：流程结束后自动最小化 WorkBuddy，不打扰用户
  5. 完整日志：每天一份 log 文件存到 logs/ 目录
  6. 失败自动截图：screenshots/ 目录留存失败现场
  7. 多种子命令：--capture 捕获模板，--test-templates 测试模板，--check-only 只检查

用法：
  python sign_in.py                      # 正常签到
  python sign_in.py --debug              # 调试模式（详细日志）
  python sign_in.py --check-only         # 只检查环境是否就绪
  python sign_in.py --capture            # 捕获新模板
  python sign_in.py --test-templates     # 测试所有模板能否匹配
"""

import argparse
import ctypes
import ctypes.wintypes
import json
import logging
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import pyautogui
from PIL import Image, ImageGrab

# ============== 路径 ==============
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
LOG_DIR = BASE_DIR / "logs"
SCREENSHOT_DIR = BASE_DIR / "screenshots"

# ============== pyautogui 全局设置 ==============
pyautogui.FAILSAFE = True   # 鼠标快速移到左上角可紧急中止
pyautogui.PAUSE = 0.05      # 每次 pyautogui 操作后等待秒数

# ============== Windows 常量 ==============
SW_RESTORE = 9
SW_MINIMIZE = 6
SW_SHOWMINNOACTIVE = 7
VK_MENU = 0x12  # Alt

# ============== 日志器 ==============
logger = logging.getLogger("signin")


def setup_logging(debug: bool = False, quiet: bool = False) -> None:
    """配置日志：每天一个文件 + 控制台（quiet 模式只输出到文件）"""
    LOG_DIR.mkdir(exist_ok=True)
    log_file = LOG_DIR / f"signin_{datetime.now():%Y%m%d}.log"

    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    if not quiet:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        logger.addHandler(ch)


def load_config(config_path: Path = CONFIG_PATH) -> dict:
    """加载 JSON 配置"""
    if not config_path.exists():
        sys.exit(f"[错误] 配置文件不存在: {config_path}")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        sys.exit(f"[错误] 配置文件 JSON 解析失败: {e}")


# ============== 窗口管理 ==============
def is_running(process_name: str) -> bool:
    """检查进程是否在运行（Windows tasklist）"""
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", f"IMAGENAME eq {process_name}", "/NH"],
            text=True,
            errors="ignore",
        )
        return process_name.lower() in out.lower()
    except Exception:
        return False


def find_window(keyword: str) -> Optional[int]:
    """按标题关键词找首个可见窗口，返回句柄或 None"""
    user32 = ctypes.windll.user32
    result = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    def enum_cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        if keyword.lower() in buf.value.lower():
            result.append(hwnd)
            return False  # 找到即停止
        return True

    user32.EnumWindows(enum_cb, 0)
    return result[0] if result else None


def activate_window(hwnd: int) -> bool:
    """激活窗口到前台（绕过 Windows 前台锁）"""
    user32 = ctypes.windll.user32
    user32.ShowWindow(hwnd, SW_RESTORE)
    time.sleep(0.2)
    user32.keybd_event(VK_MENU, 0, 0, 0)        # Alt down
    user32.SetForegroundWindow(hwnd)
    user32.keybd_event(VK_MENU, 0, 2, 0)        # Alt up
    time.sleep(0.3)
    return user32.GetForegroundWindow() == hwnd


def minimize_window(hwnd: int) -> None:
    """最小化窗口（SW_MINIMIZE 不抢焦点）"""
    ctypes.windll.user32.ShowWindow(hwnd, SW_MINIMIZE)


# ============== 截图 ==============
def grab_all_screens() -> Tuple[Image.Image, int, int]:
    """截取整个虚拟屏幕（支持多屏），返回 (图像, 虚拟屏原点x, 虚拟屏原点y)"""
    img = ImageGrab.grab(all_screens=True)
    user32 = ctypes.windll.user32
    vx = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
    vy = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
    return img, vx, vy


# ============== 图像匹配 ==============
def load_template(path: Path, required: bool = True) -> Optional[Image.Image]:
    """加载模板图片（用 PIL 加载，支持中文路径）"""
    if not path.exists():
        if required:
            sys.exit(f"[错误] 缺少模板图片: {path}")
        return None
    img = Image.open(path).convert("RGB")
    logger.debug(f"已加载模板: {path.name} ({img.width}x{img.height})")
    return img


def find_image(
    template: Image.Image,
    confidence: float,
    use_grayscale: bool,
    timeout: float,
    interval: float,
    desc: str,
) -> Optional[Tuple[int, int, int, int]]:
    """
    在所有显示器画面中循环查找模板，找到返回 (center_x, center_y, w, h)，超时返回 None。
    灰度匹配能提速 30%+，且对轻微颜色变化更鲁棒。
    """
    tmpl_proc = template.convert("L") if use_grayscale else template
    deadline = time.time() + timeout
    attempt = 0

    while time.time() < deadline:
        attempt += 1
        try:
            haystack, vx, vy = grab_all_screens()
            haystack_proc = haystack.convert("L") if use_grayscale else haystack
            box = pyautogui.locate(tmpl_proc, haystack_proc, confidence=confidence)
        except pyautogui.ImageNotFoundException:
            box = None
        except Exception as e:
            logger.debug(f"图像匹配异常: {type(e).__name__}: {e}")
            box = None

        if box is not None:
            cx = box.left + box.width // 2 + vx
            cy = box.top + box.height // 2 + vy
            logger.info(
                f"✓ 找到「{desc}」({template.size[0]}x{template.size[1]}) -> 中心 ({cx}, {cy})，第 {attempt} 次"
            )
            return (cx, cy, box.width, box.height)

        remaining = max(0, int(deadline - time.time()))
        logger.info(f"… 等待「{desc}」… 剩余 {remaining}s（第 {attempt} 次）")
        time.sleep(interval)

    return None


def click_at(x: int, y: int, desc: str = "") -> None:
    """点击坐标"""
    pyautogui.click(x, y)
    logger.info(f"🖱 已点击 ({x}, {y}){(' — ' + desc) if desc else ''}")


# ============== 失败诊断 ==============
def save_failure_screenshot(stage: str) -> Optional[Path]:
    """保存失败现场截图，返回路径"""
    try:
        SCREENSHOT_DIR.mkdir(exist_ok=True)
        img, _, _ = grab_all_screens()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = SCREENSHOT_DIR / f"fail_{stage}_{ts}.png"
        img.save(path)
        logger.error(f"📸 已保存失败现场截图: {path}")
        return path
    except Exception as e:
        logger.warning(f"保存失败截图异常: {e}")
        return None


# ============== 业务逻辑 ==============
def launch_app(cfg: dict) -> Optional[int]:
    """启动或激活 WorkBuddy，返回窗口句柄"""
    exe = Path(cfg["workbuddy_exe"])
    window_keyword = cfg.get("window_keyword", "WorkBuddy")

    if not exe.exists():
        logger.error(f"找不到 WorkBuddy 可执行文件: {exe}")
        return None

    if is_running(exe.name):
        logger.info(f"💡 {exe.name} 已在运行，直接定位窗口")
    else:
        logger.info(f"🚀 启动 {exe}")
        try:
            subprocess.Popen([str(exe)], cwd=str(exe.parent))
        except Exception as e:
            logger.error(f"启动失败: {e}")
            return None
        wait_s = cfg.get("app_start_wait", 15)
        logger.info(f"⏳ 等待 {wait_s}s 让界面加载")
        time.sleep(wait_s)

    # 等待窗口出现
    timeout = cfg.get("window_timeout", 30)
    deadline = time.time() + timeout
    logger.info(f"🔍 搜索标题含「{window_keyword}」的窗口…")
    while time.time() < deadline:
        hwnd = find_window(window_keyword)
        if hwnd:
            return hwnd
        time.sleep(1)

    logger.error(f"⏰ 超时 {timeout}s 未找到窗口")
    return None


def run_signin(cfg: dict) -> int:
    """主签到流程，返回退出码（0=成功，1=失败，2=用户中止）"""
    logger.info("=" * 60)
    logger.info("WorkBuddy 自动签到启动")
    logger.info("=" * 60)

    hwnd = launch_app(cfg)
    if not hwnd:
        return 1

    # 激活窗口到前台（短暂抢焦点，签到完会立刻最小化）
    if not activate_window(hwnd):
        logger.warning("窗口激活未完全成功（前台锁），继续尝试")

    confidence = cfg.get("confidence", 0.85)
    use_gs = cfg.get("use_grayscale", True)
    click_timeout = cfg.get("click_timeout", 30)
    check_timeout = cfg.get("check_timeout", 5)
    verify_timeout = cfg.get("verify_timeout", 10)
    interval = cfg.get("step_interval", 0.8)
    after_click = cfg.get("after_click_wait", 2.0)
    minimize_end = cfg.get("minimize_at_end", True)

    try:
        # -------- Step 1: 点击头像 --------
        tmpl = load_template(BASE_DIR / cfg["avatar_template"])
        result = find_image(tmpl, confidence, use_gs, click_timeout, interval, cfg.get("avatar_desc", "头像"))
        if not result:
            save_failure_screenshot("avatar")
            logger.error("❌ 步骤 1 失败：未找到头像")
            return 1
        click_at(result[0], result[1], cfg.get("avatar_desc", "头像"))
        time.sleep(after_click)

        # -------- Step 2: 点击 Buddy 加油站 --------
        tmpl = load_template(BASE_DIR / cfg["station_template"])
        result = find_image(tmpl, confidence, use_gs, click_timeout, interval, cfg.get("station_desc", "Buddy 加油站"))
        if not result:
            save_failure_screenshot("station")
            logger.error("❌ 步骤 2 失败：未找到 Buddy 加油站")
            return 1
        click_at(result[0], result[1], cfg.get("station_desc", "Buddy 加油站"))
        time.sleep(after_click)

        # -------- Step 3: 检查「已签到」去重 --------
        checked_path = BASE_DIR / cfg.get("checked_template", "4_checked.png")
        if checked_path.exists():
            tmpl = load_template(checked_path, required=False)
            if tmpl is not None:
                result = find_image(
                    tmpl, confidence, use_gs, check_timeout, interval,
                    cfg.get("checked_desc", "已签到标记"),
                )
                if result:
                    logger.info("=" * 60)
                    logger.info("✅ 今天已经签到过，跳过本次操作")
                    logger.info("=" * 60)
                    if minimize_end:
                        minimize_window(hwnd)
                    return 0
        else:
            logger.info(
                f"💡 未配置「{checked_path.name}」，跳过已签到检查（运行 sign_in.py --capture 可补）"
            )

        # -------- Step 4: 点击「立即领取」 --------
        tmpl = load_template(BASE_DIR / cfg["sign_template"])
        result = find_image(tmpl, confidence, use_gs, click_timeout, interval, cfg.get("sign_desc", "立即领取"))
        if not result:
            save_failure_screenshot("sign")
            logger.error("❌ 步骤 4 失败：未找到立即领取")
            return 1
        click_at(result[0], result[1], cfg.get("sign_desc", "立即领取"))
        time.sleep(after_click)

        # -------- Step 5: 验证签到成功（可选） --------
        if checked_path.exists():
            tmpl = load_template(checked_path, required=False)
            if tmpl is not None:
                result = find_image(
                    tmpl, confidence, use_gs, verify_timeout, interval,
                    cfg.get("checked_desc", "签到成功验证"),
                )
                if result:
                    logger.info("✓ 签到成功验证通过")
                else:
                    logger.warning("⚠ 未能在规定时间内验证签到成功，但点击已完成")

        logger.info("=" * 60)
        logger.info("🎉 签到流程执行完毕")
        logger.info("=" * 60)

        if minimize_end:
            logger.info("💤 最小化 WorkBuddy 窗口（静默模式）")
            minimize_window(hwnd)

        return 0

    except pyautogui.FailSafeException:
        logger.error("🛑 用户触发了 FailSafe（鼠标移到左上角），脚本已中止")
        return 2
    except Exception as e:
        logger.exception(f"💥 脚本异常: {e}")
        save_failure_screenshot("exception")
        return 1


# ============== 模板捕获工具 ==============
def capture_templates() -> int:
    """
    交互式模板捕获工具：提示用户将目标元素放好，截取区域保存为模板。
    适用场景：4_checked.png 等需要新增的模板。
    """
    print("=" * 60)
    print("📷 模板捕获工具")
    print("=" * 60)
    print("使用说明：")
    print("  1. 在屏幕上准备好要捕获的元素（如已签到按钮）")
    print("  2. 选择下方模式之一：")
    print("     [f] 整屏截图（之后再用图片工具裁剪）")
    print("     [r] 鼠标拖拽选择区域（推荐）")
    print("     [q] 退出")
    print()

    while True:
        try:
            choice = input("请选择模式 (f/r/q): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return 1

        if choice == "q":
            return 0
        elif choice == "f":
            name = input("保存文件名（不含路径，例如 4_checked.png）: ").strip()
            if not name:
                continue
            if not name.lower().endswith(".png"):
                name += ".png"
            path = BASE_DIR / name
            img, _, _ = grab_all_screens()
            img.save(path)
            print(f"✅ 已保存: {path} ({img.size[0]}x{img.size[1]})")
        elif choice == "r":
            name = input("保存文件名（不含路径，例如 4_checked.png）: ").strip()
            if not name:
                continue
            if not name.lower().endswith(".png"):
                name += ".png"
            path = BASE_DIR / name
            print("👉 移动鼠标到区域左上角，按 Enter 开始…")
            input()
            x1, y1 = pyautogui.position()
            print(f"   起点: ({x1}, {y1})")
            print("👉 移动鼠标到区域右下角，按 Enter 结束…")
            input()
            x2, y2 = pyautogui.position()
            print(f"   终点: ({x2}, {y2})")
            if x2 <= x1 or y2 <= y1:
                print("❌ 区域无效，重来")
                continue
            x1, x2 = sorted([x1, x2])
            y1, y2 = sorted([y1, y2])
            w, h = x2 - x1, y2 - y1
            img = pyautogui.screenshot(region=(x1, y1, w, h))
            img.save(path)
            print(f"✅ 已保存: {path} ({w}x{h})")
        else:
            print("⚠ 无效输入")
        print()

        again = input("继续捕获？(y/n): ").strip().lower()
        if again != "y":
            break
    return 0


# ============== 模板测试 ==============
def test_templates(cfg: dict) -> int:
    """测试 config 中所有模板是否能在当前屏幕匹配到（不点击）"""
    print("=" * 60)
    print("🧪 模板测试：尝试在当前屏幕匹配每个模板")
    print("=" * 60)
    keys = [
        ("avatar_template", "avatar_desc"),
        ("station_template", "station_desc"),
        ("sign_template", "sign_desc"),
    ]
    checked = cfg.get("checked_template")
    if checked:
        keys.append((checked, "checked_desc"))

    confidence = cfg.get("confidence", 0.85)
    use_gs = cfg.get("use_grayscale", True)
    fail = 0
    for tmpl_key, desc_key in keys:
        path = BASE_DIR / cfg[tmpl_key]
        tmpl = load_template(path, required=False)
        if tmpl is None:
            print(f"⚠ 跳过 {cfg[tmpl_key]}: 文件不存在")
            continue
        result = find_image(tmpl, confidence, use_gs, 5, 0.5, cfg.get(desc_key, path.stem))
        if result:
            print(f"✅ {cfg[desc_key]} ({cfg[tmpl_key]}) -> 匹配成功 @ ({result[0]}, {result[1]})")
        else:
            print(f"❌ {cfg[desc_key]} ({cfg[tmpl_key]}) -> 未匹配")
            fail += 1
    print("=" * 60)
    return 0 if fail == 0 else 1


# ============== 环境检查 ==============
def check_only(cfg: dict) -> int:
    """只检查环境：Python 依赖、exe 路径、模板文件，不执行签到"""
    print("=" * 60)
    print("🔍 环境检查")
    print("=" * 60)
    ok = True

    # 配置文件
    print(f"[OK] 配置文件: {CONFIG_PATH}")

    # exe
    exe = Path(cfg["workbuddy_exe"])
    if exe.exists():
        print(f"[OK] WorkBuddy 可执行文件: {exe}")
    else:
        print(f"[FAIL] 找不到 WorkBuddy: {exe}")
        ok = False

    # 进程
    if is_running(exe.name):
        print(f"[OK] 进程 {exe.name} 正在运行")
    else:
        print(f"[WARN] 进程 {exe.name} 当前未运行（脚本会自动启动）")

    # 模板
    for key in ["avatar_template", "station_template", "sign_template", "checked_template"]:
        if key not in cfg:
            continue
        p = BASE_DIR / cfg[key]
        if p.exists():
            print(f"[OK] 模板 {key}: {p.name} ({p.stat().st_size} bytes)")
        else:
            tag = "WARN" if key == "checked_template" else "FAIL"
            print(f"[{tag}] 模板 {key}: 缺失 {p}")
            if key != "checked_template":
                ok = False

    # 日志目录
    LOG_DIR.mkdir(exist_ok=True)
    print(f"[OK] 日志目录: {LOG_DIR}")

    print("=" * 60)
    print("✅ 环境就绪" if ok else "❌ 环境存在问题，请先修复")
    return 0 if ok else 1


# ============== 入口 ==============
def main() -> int:
    parser = argparse.ArgumentParser(
        description="WorkBuddy 自动签到脚本（优化版）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
示例:
  python sign_in.py                  # 正常签到
  python sign_in.py --debug          # 调试模式
  python sign_in.py --check-only     # 只检查环境
  python sign_in.py --capture        # 捕获新模板（用于补充 4_checked.png）
  python sign_in.py --test-templates # 测试所有模板能否匹配
""",
    )
    parser.add_argument("--config", default=str(CONFIG_PATH), help="配置文件路径")
    parser.add_argument("--debug", action="store_true", help="启用 DEBUG 级别日志")
    parser.add_argument("--quiet", action="store_true", help="静默模式：日志只写文件，不输出控制台")
    parser.add_argument("--check-only", action="store_true", help="只检查环境，不执行签到")
    parser.add_argument("--capture", action="store_true", help="启动模板捕获工具")
    parser.add_argument("--test-templates", action="store_true", help="测试所有模板能否匹配")
    args = parser.parse_args()

    setup_logging(debug=args.debug, quiet=args.quiet)

    logger.info("=" * 60)
    logger.info(f"WorkBuddy 自动签到 @ {datetime.now():%Y-%m-%d %H:%M:%S}")
    logger.info("=" * 60)

    # 加载配置（仅 capture 不需要）
    cfg = {}
    if not args.capture:
        try:
            cfg = load_config(Path(args.config))
        except SystemExit:
            raise
        except Exception as e:
            logger.error(f"加载配置失败: {e}")
            return 1

    # 分发
    if args.capture:
        return capture_templates()
    if args.check_only:
        return check_only(cfg)
    if args.test_templates:
        return test_templates(cfg)
    return run_signin(cfg)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[中止] 用户中断")
        sys.exit(2)
