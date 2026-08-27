# WorkBuddy 自动签到

一个在 Windows 上自动完成 WorkBuddy 桌面端「签到领积分」流程的脚本。每天定时静默运行，无需手动操作，并带「已签到」去重、失败截图、灰度模板匹配等能力。

> ⚠️ 仅支持 **Windows** 平台（依赖 `pyautogui`、`Pillow` 以及 Windows 窗口/任务计划 API）。

---

## 一、功能特性

- **一键签到**：自动点击 `头像 → Buddy 加油站 → 立即领取`，还原完整手动流程。
- **静默后台**：签到完成后自动最小化 WorkBuddy 窗口，不打断你正在做的工作。
- **已签到去重**：进站后先识别「已签到」标记（4_checked.png），识别到就直接跳过，避免重复点击。
- **灰度模板匹配**：使用 `convert("L")` 灰度匹配，速度更快、对轻微颜色/抗锯齿差异更鲁棒。
- **完整日志**：每天一份日志（`logs/signin_YYYYMMDD.log`）。
- **失败现场截图**：未识别到元素时保存整屏截图到 `screenshots/`，方便排查。
- **多种子命令**：`--check-only` 环境检查、`--capture` 模板捕获、`--test-templates` 模板测试、`--debug` 调试。
- **定时任务**：通过 `install_task.bat` 注册 Windows 计划任务，每天 12:30 自动执行（时间可改）。

---

## 二、环境要求

| 项目 | 要求 |
|---|---|
| 操作系统 | Windows 10 / 11 |
| Python | 3.8 及以上（建议 3.11+） |
| WorkBuddy | 已安装桌面端 |
| 依赖 | `pyautogui`、`opencv-python`、`pillow` |

---

## 三、安装步骤

### 1. 获取代码

```bash
git clone <你的仓库地址>
cd workbuddy签到
```

或直接从仓库下载 ZIP 解压。

### 2. 创建虚拟环境并安装依赖

```bash
# 在项目根目录执行
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

> 依赖列表（requirements.txt）：
> ```
> pyautogui
> opencv-python
> pillow
> ```

### 3. 准备配置文件

仓库里**不包含** `config.json`（已在 `.gitignore` 中排除，含你的个人路径）。请基于示例复制一份：

```bash
copy config.example.json config.json
```

然后编辑 `config.json`，把 `workbuddy_exe` 改成**你本机** WorkBuddy 的真实路径：

```json
{
  "workbuddy_exe": "C:\\Program Files\\WorkBuddy\\WorkBuddy.exe",
  ...
}
```

> 若不确定安装路径：在桌面快捷方式上「右键 → 属性 → 目标」即可看到。

### 4. 准备模板图片

脚本通过比对屏幕上的小图标来定位点击位置，需要 4 张模板图（PNG）：

| 文件 | 用途 | 是否已在仓库 |
|---|---|---|
| `1_avatar.png` | 头像入口 | ✅ 已提供（但映射的是原作者的头像，**其他用户请重新截取自己的头像**）|
| `2_buddylogo.png` | Buddy 加油站入口 | ✅ 已提供 |
| `3_sign.png` | 「立即领取」按钮 | ✅ 已提供 |
| `4_checked.png` | 「已签到」标记（去重用）| ❌ 需你自己截取（可选但强烈建议）|

**重要**：仓库里的 `1_avatar.png` 是原作者的头像截图，**换台电脑必须重新截取自己的头像**，否则脚本定位不到。截取方法见下方「模板捕获」。

> 如果暂时不提供 `4_checked.png`，脚本会跳过「已签到」检查（每次都点一遍），功能不受影响，只是少了去重。

### 5. 验证环境

```bash
.venv\Scripts\python.exe sign_in.py --check-only
```

输出应为：

```
[OK] 配置文件: .../config.json
[OK] WorkBuddy 可执行文件: ...
[WARN] 进程 WorkBuddy.exe 当前未运行（脚本会自动启动）
[OK] 模板 avatar_template: 1_avatar.png (...)
[OK] 模板 station_template: 2_buddylogo.png (...)
[OK] 模板 sign_template: 3_sign.png (...)
[WARN] 模板 checked_template: 缺失 .../4_checked.png   # 没截 4 号图时会出现，可忽略
...
✅ 环境就绪
```

出现 `[OK]` 且最后为 `✅ 环境就绪` 即表示可以运行。

---

## 四、模板捕获（截取你自己的头像 / 已签到标记）

### 方法 A：用 `capture_template.py`（推荐）

```bash
# 截取「已签到」标记，保存为 4_checked.png
.venv\Scripts\python.exe capture_template.py --name 4_checked.png
```

按提示操作：

1. 先把 WorkBuddy 调到**已签到**的界面（出现「已签到」字样）。
2. 把鼠标移到「已签到」文字区域的**左上角**，按 Enter。
3. 移动鼠标到该区域**右下角**，按 Enter。
4. 脚本会保存为该 PNG。

截取头像同理（替换文件名即可）。截完建议跑一次测试：

```bash
.venv\Scripts\python.exe sign_in.py --test-templates
```

### 方法 B：用 `sign_in.py --capture`

交互式捕获，支持整屏截图 / 拖拽选择区域两种模式：

```bash
.venv\Scripts\python.exe sign_in.py --capture
```

---

## 五、使用方式

### 方式一：手动运行

双击 `run_signin.bat`，或在终端执行：

```bash
.venv\Scripts\python.exe sign_in.py
```

脚本会启动（或激活）WorkBuddy → 依次点击 → 完成后最小化。运行过程与结果记录在 `logs/` 中。

> **紧急中止**：把鼠标快速移到屏幕**左上角**，触发 pyautogui FailSafe，脚本会立即停止。

### 方式二：定时自动运行（推荐）

以**管理员身份**打开 CMD，进入项目目录，注册 Windows 计划任务：

```bash
install_task.bat install
```

注册成功后，每天 **12:30** 会自动静默签到。

常用管理命令：

| 命令 | 作用 |
|---|---|
| `install_task.bat install` | 创建/覆盖每天 12:30 的计划任务（需管理员）|
| `install_task.bat status` | 查看任务状态、下次运行时间 |
| `install_task.bat run` | 立即运行一次（测试用，不改动计划）|
| `install_task.bat log` | 打开日志目录 |
| `install_task.bat uninstall` | 卸载定时任务 |

> 想换时间？编辑 `install_task.bat` 顶部的 `set "TRIGGER_TIME=12:30"`，改成你要的时间，再重跑 `install_task.bat install`。

---

## 六、命令行参数

| 参数 | 说明 |
|---|---|
| _(无)_ | 正常执行签到流程 |
| `--debug` | 输出 DEBUG 级别详细日志 |
| `--quiet` | 静默模式：日志只写文件，不输出控制台（计划任务默认启用）|
| `--check-only` | 只检查环境（Python 依赖 / exe 路径 / 模板文件），不签到 |
| `--capture` | 启动交互式模板捕获工具 |
| `--test-templates` | 测试所有模板能否在当前屏幕匹配（不点击）|
| `--config <路径>` | 指定配置文件路径（默认 `config.json`）|

---

## 七、配置文件说明（config.json / config.example.json）

| 字段 | 默认值 | 说明 |
|---|---|---|
| `workbuddy_exe` | — | WorkBuddy 可执行文件绝对路径（**必改**）|
| `window_keyword` | `"WorkBuddy"` | 定位窗口时的标题关键词 |
| `confidence` | `0.85` | 模板匹配置信度，越低越易匹配但越易误判 |
| `use_grayscale` | `true` | 是否使用灰度匹配（更快、更稳）|
| `app_start_wait` | `15` | 启动 WorkBuddy 后等待界面加载的秒数 |
| `window_timeout` | `30` | 等待窗口出现的超时秒数 |
| `click_timeout` | `30` | 每一步查找元素的超时秒数 |
| `check_timeout` | `5` | 去重检查（4_checked）的超时秒数 |
| `verify_timeout` | `10` | 点击后验证签到成功的超时秒数 |
| `step_interval` | `0.8` | 每次查找之间的间隔秒数 |
| `after_click_wait` | `2.0` | 每次点击后的等待秒数 |
| `minimize_at_end` | `true` | 流程结束后最小化窗口 |
| `avatar_template` | `1_avatar.png` | 头像模板文件名 |
| `station_template` | `2_buddylogo.png` | Buddy 加油站模板文件名 |
| `sign_template` | `3_sign.png` | 立即领取模板文件名 |
| `checked_template` | `4_checked.png` | 已签到标记模板文件名（缺失则跳过去重）|

---

## 八、常见问题 / 排错

**Q：脚本报「找不到 WorkBuddy 可执行文件」？**
A：检查 `config.json` 里的 `workbuddy_exe` 路径是否与你本机一致。

**Q：提示「未找到头像 / Buddy 加油站 / 立即领取」？**
A：通常是模板图与当前界面不一致（换了分辨率、主题、账号）。重新截取对应模板（见第四节），再跑 `--test-templates` 验证。注意仓库自带的 `1_avatar.png` 是作者头像，换人必须重截。

**Q：签到流程没反应 / 窗口没被激活？**
A：脚本在点击前会短暂把 WorkBuddy 激活到前台。若被系统前台锁挡住，稍等或手动点一下窗口即可；可临时关闭 `minimize_at_end` 观察过程。

**Q：计划任务到点没跑？**
A：①确认是**管理员**安装的；②`install_task.bat status` 查看状态；③电脑在 12:30 需处于开机、唤醒（未睡眠）且已登录状态。

**Q：日志在哪里看？**
A：`logs/signin_YYYYMMDD.log`；或 `install_task.bat log` 直接打开目录。失败现场截图在 `screenshots/`。

---

## 九、隐私与安全提示

本仓库为便于协作已尽量脱敏，但使用时请注意：

- **`config.json` 含本机绝对路径**，已被 `.gitignore` 排除，**不要提交**。
- **`logs/` 含屏幕坐标、精确时间戳；`screenshots/` 含整屏截图（可能泄露私人对话）**，均已排除，**不要提交**。
- 仓库自带的 `1_avatar.png` 含原作者头像信息，公开发布前建议替换为你自己的或不包含个人信息的截图。
- 推送前务必执行 `git status` 逐一核对，确认无上述文件被纳入版本库。

---

## 十、卸载

```bash
install_task.bat uninstall   # 删除计划任务
```

随后可直接删除整个项目文件夹。`.venv/`、`logs/`、`screenshots/`、`config.json`、`.workbuddy/` 等均为本地生成物，删除无副作用。
