# 抖音自动续火花（Douyin Spark）

每天在设定时间，用**抖音网页版私信**，给自己名单里的好友挨个发一条消息，帮聊天火花不断。
纯本地运行的 Windows 桌面小工具：扫码登录自己的号 → 勾选好友 → 一键群发，发送全程后台静默，不弹浏览器窗口。

![界面预览](docs/screenshot.png)

> 只驱动 `https://www.douyin.com/chat` 的网页界面，不调用私有接口、不改浏览器指纹、不绕验证码，登录态只存在你自己电脑上，不上传任何数据。

---

## 目录

- [功能](#功能)
- [风险与边界（先看）](#风险与边界先看)
- [用法一：直接下 exe（推荐给不想装环境的人）](#用法一直接下-exe推荐给不想装环境的人)
- [用法二：从源码运行](#用法二从源码运行)
- [首次使用三步](#首次使用三步)
- [配置说明](#配置说明)
- [命令行](#命令行)
- [打包单文件 exe](#打包单文件-exe)
- [工作原理与选择器](#工作原理与选择器)
- [常见问题](#常见问题)
- [免责声明](#免责声明)
- [License](#license)

---

## 功能

模块分类：好友管理
核心功能点：从抖音导入会话
功能详细说明：读出你私信侧栏的全部会话（边滚动虚拟列表边收集），弹窗里按「抖音昵称 / 火花天数 / 最近消息」勾选，勾几个加几个，不用手打昵称。
核心功能点：手动增删改
功能详细说明：也支持自己添加昵称、改备注、临时启用/停用来控制本轮发给谁。
核心功能点：按勾选发送
功能详细说明：主列表 Ctrl/Shift 多选，只给选中的那几个人发，不会误伤名单里的其他人。

模块分类：发送
核心功能点：一键执行
功能详细说明：按会话昵称在侧栏精确匹配进会话（不是模糊搜索，避免把 `twx` 发成 `twx2`），在输入框键入文案后回车发送，靠「输入框是否被清空」判断是否真的发出去了。
核心功能点：后台静默
功能详细说明：默认无头模式，任务栏不会多出浏览器窗口、不抢焦点；只有扫码登录那一步会开窗口。
核心功能点：文案随机
功能详细说明：支持多条模板随机挑一条，可用 `{date}` `{days}` `{emoji}` 变量，避免每天发一模一样的字。
核心功能点：失败重试
功能详细说明：单个好友失败自动重试（默认 2 次、间隔 90 秒），不会一条卡住整轮。

模块分类：定时
核心功能点：窗口内随机
功能详细说明：在 `08:30~23:00` 之间随机取一个时间点执行，比固定整点更像真人。
核心功能点：固定时刻 / 纯手动
功能详细说明：也可以固定每天 `09:30`，或只在点按钮时执行。
核心功能点：每日上限与间隔
功能详细说明：默认每天最多 20 人、每人之间随机间隔 6~14 秒（界面可改，最小 2 秒）、当天发过的自动跳过；没发成功的只等 1.5~3 秒就换下一位，不拖时间。

模块分类：稳定性
核心功能点：单实例锁
功能详细说明：软件和计划任务同时跑会抢浏览器资料，检测到占用会提示而不是崩溃。
核心功能点：静音启动
功能详细说明：内置浏览器以静音参数启动，后台发送不会突然外放声音。
核心功能点：日志可复制
功能详细说明：右侧深色日志区支持拖选、`Ctrl+C` / `Ctrl+A`、右键「复制选中 / 复制全部」，出错直接把日志贴出来。
核心功能点：异常自觉上报
功能详细说明：进程被杀、断电这类非正常退出会在下次启动时重置当日状态并写日志，避免「今天怎么没发」。
核心功能点：登录失效提醒
功能详细说明：登录态过期导致本轮一条都没发时，界面顶部立刻出红色横幅（带「去登录」按钮）、弹窗加提示音；计划任务后台跑则发 Windows 通知，通知不可用就退回 60 秒自动关闭的置顶弹窗。同时把「本轮未发送」记进 `data\state.json`，下次打开软件仍能看到横幅，直到重新登录成功才消失；弹窗同一天只弹一次。

---

## 风险与边界（先看）

1. **火花要双方互动**。这是抖音的连续聊天机制，本工具只完成你这一侧的发送；部分规则下要对方也回消息才算续上，工具替不了对方。
2. **自动化有账号风险**。机器操作可能被平台判定非真人，存在私信被限制、账号被风控的可能。默认已做随机时间、随机间隔、每日上限、当天不重复等控制，建议只加常聊的熟人，控制在 20 人以内。
3. **别拿去做营销群发或骚扰陌生人**。给人添麻烦的事别干，也别拿这个号去接单。
4. 这是个人自用的小工具，**不保证长期可用**：抖音前端改版导致选择器失效时，需要按 [工作原理与选择器](#工作原理与选择器) 一节自己补一下。

---

## 用法一：直接下 exe（推荐给不想装环境的人）

到 [Releases](https://github.com/F0ran9/douyin-spark/releases/latest) 下载最新的 `DouyinSpark.exe`，**放到一个单独的文件夹里**，双击运行（下下来想改名成「抖音续火花.exe」也可以，不影响）。

- 单文件绿色版（约 54 MB），内置浏览器驱动，不需要装 Python。
- 会用到你电脑上的 Chrome；没装 Chrome 会自动退到 Microsoft Edge（Win10/11 自带）。
- 首次运行会在 exe 同目录自动生成 `config.json`、`data\`、`logs\`；目录不可写时落到 `%LOCALAPPDATA%\DouyinSpark`。
- 程序没做数字签名，Windows 可能提示「未知发布者」，点「更多信息 → 仍要运行」，或把文件夹加进杀软白名单。

**零依赖版（连 Chrome/Edge 都不需要）**：仓库里另有打包脚本 `app-bundle.spec`，把 Playwright 的 Chromium 一起打进 `_internal`，产出文件夹版（约 600 MB，压缩后约 230 MB）。启动时优先用内置 Chromium，找不到才退回系统浏览器：

```powershell
.venv\Scripts\pyinstaller.exe app-bundle.spec --noconfirm --clean --distpath dist_bundle
```

分发时把整个 `抖音续火花` 文件夹压成 zip，对方解压后双击 exe 即可，`exe` 和 `_internal` 必须放在一起。

**发给朋友用**：直接把 exe 发过去就行（微信/QQ 传文件、或打包成 zip）。对方拿到后自己扫码登录自己的抖音号——登录态不会跟着 exe 走，你的好友名单也不在 exe 里，各用各的。

---

## 用法二：从源码运行

需要 Python 3.10+（开发用的是 3.12）。

```powershell
git clone https://github.com/F0ran9/douyin-spark.git
cd douyin-spark
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

`main.py` 不带参数就是打开图形界面；带参数走命令行（见 [命令行](#命令行)）。

---

## 首次使用三步

1. 点右上角 **「登录 / 检测登录」**，在弹出的浏览器窗口里用抖音 App 扫码，登录成功后窗口自动关闭。
2. 点好友卡片的 **「从抖音导入会话」**，在弹窗里勾上想续火花的人 → 「添加选中（N）」。

![导入会话](docs/import-dialog.png)

3. 主列表里全选（或按需多选），点 **「立即执行（选中）」**。

想每天自动跑：双击 `设置每天定时.bat` 注册计划任务（默认每天 09:30 后台静默跑一轮）；不想要了就双击 `取消每天定时.bat`。

---

## 配置说明

配置文件是 exe / 项目同目录的 `config.json`（首次运行自动生成，结构见 `config.example.json`）。界面能改大部分，也可以直接编辑这个 JSON，改完在界面点「保存设置」或在软件重启后生效。

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `account.headless` | `true` | 发送时后台静默（不弹浏览器）；排错可设 `false` |
| `account.chat_url` | `https://www.douyin.com/chat` | 私信页地址 |
| `schedule.mode` | `window` | `window` 窗口内随机 / `fixed` 固定时刻 / `manual` 只手动 |
| `schedule.window_start` / `window_end` | `08:30` / `23:00` | 随机窗口 |
| `schedule.fixed_time` | `09:30` | 固定模式的时间点 |
| `schedule.max_per_day` | `20` | 每天最多发几个人 |
| `schedule.min_interval_sec` / `max_interval_sec` | `6` / `14` | 成功发送后到下一个人的随机间隔（秒），越小越快；低于 5 秒有被限流 / 风控的风险 |
| `schedule.retry_times` / `retry_delay_sec` | `2` / `90` | 单个人失败的重试次数与间隔 |
| `schedule.skip_if_sent` | `true` | 当天已经发过的人跳过 |
| `message.templates` | 4 条 | 文案模板，随机选一条；支持 `{date}` `{days}` `{emoji}` |
| `message.append_days` | `false` | 是否把火花天数附在文案后面 |
| `notify.login_expired` | `true` | 登录失效时是否提醒（界面横幅 + 弹窗 + 提示音） |
| `notify.popup` | `true` | 计划任务 / 无界面运行时是否额外发系统通知（失败回退置顶弹窗） |
| `engine.type_delay_ms` | `60` | 逐字键入的间隔（更快更容易被识别为机器） |
| `engine.login_timeout_sec` | `300` | 等扫码的时长 |
| `friends[]` | `[]` | 好友名单：`id` / `name`（须与抖音昵称完全一致）/ `note` / `enabled` |

`data\state.json` 存当天发送记录（谁发过、成功失败），删掉它等于清空「今天发过」的判断。

---

## 命令行

```powershell
python main.py                      # 图形界面
python main.py --login              # 只做扫码登录（会开窗口）
python main.py --status             # 检测登录态（无头，不弹窗口）
python main.py --list-conversations # 列出私信会话（只读，不发消息）
python main.py --run-once           # 立即执行一轮（计划任务调的就是它）
python main.py --run-once --only 张三 李四   # 只给指定人发
python main.py --run-once --force   # 忽略「今天已发过」，强制再发
python main.py --run-once --dry-run --headless --only 张三
                                    # 试运行：定位会话 + 填文案，但不发送
python main.py --run-once --no-alert # 登录失效时只写日志，不弹窗/不发通知
```

`--dry-run` 是改选择器时最该用的命令：不会真的打扰任何人，只看能不能找到会话、能不能把字打进输入框。

---

## 打包单文件 exe

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\pyinstaller.exe app.spec --noconfirm --clean
```

产物在 `dist\抖音续火花.exe`（约 56 MB，内含 Playwright 驱动）。

---

## 工作原理与选择器

### 浏览器从哪来（三层定位）

Playwright 的 `channel="chrome"` / `"msedge"` **不查注册表**，它只是拿环境变量当根目录拼固定子路径，挨个判断存在：

```
LOCALAPPDATA | PROGRAMFILES | PROGRAMFILES(X86) | HOMEDRIVE\Program Files | HOMEDRIVE\Program Files (x86)
   └─ + \Google\Chrome\Application\chrome.exe
   └─ + \Microsoft\Edge\Application\msedge.exe
```

所以「装在 D 盘自定义目录」「绿色便携版」这类情况 `channel` 会直接找不到。本项目的启动顺序是：

1. **内置 Chromium**（`_internal\ms-playwright\chromium-*\chrome-win*\chrome.exe`，零依赖版才有）
2. **注册表定位**：读 `HKCU`/`HKLM`（含 `WOW6432Node`）的 `App Paths\chrome.exe`、`msedge.exe` 默认值，拿到真实路径交给 `executable_path`，**与盘符无关**
3. `channel="chrome"` → `channel="msedge"` → Playwright 自带 Chromium

日志会直接写明用了哪一层，例如 `使用系统 Chrome 内核（注册表定位：D:\Apps\Chrome\chrome.exe）`，排错先看这一行。

Playwright 用 `launch_persistent_context` 起一个持久化浏览器资料（`data\profile-default`，登录态就存在这），打开私信页后按 DOM 操作：

| 用途 | 选择器 |
| --- | --- |
| 会话列表项 | `div[data-e2e="conversation-item"]` |
| 会话昵称 | `.conversationConversationItemtitle`（首行） |
| 火花天数 | `.commonStreaknormalText` |
| 最近消息时间 | `.ConversationItemTagNextToTitletimeStr` |
| 聊天输入框 | `div[contenteditable="true"].messageEditorinputArea` |
| 当前会话标题 | `.RightPanelHeadertitle` |
| 搜索框（兜底） | `input[placeholder*="搜索"]` |

几个实测得来的结论，改代码时别踩：

- **没有发送按钮**。抖音私信只能回车发送，所以「发出去了没有」的判据是 *回车后输入框是否被清空*，没清空再补试 `Ctrl+Enter`。
- 输入框是 `contenteditable`，里面会有零宽字符（`\u200b`），比较内容前要 `_norm()` 清掉，否则会误判「没发出去」。
- 登录成功后页面要几秒才把会话渲染出来，**自检必须轮询等待**（当前最多 20~25 秒，判据是「会话条目出现」），一秒就查必然误报「未找到搜索框」。
- 侧栏是虚拟列表，会话多的时候要边滚动边收集，最后滚回顶部；不滚只能读到首屏十几条。
- 进会话优先走「侧栏昵称精确匹配点击」，搜索框只作兜底——搜索是模糊匹配，容易点错人。

`tools\` 里是当时用来验证这些结论的探针脚本（DOM 探测、滚动探测、试运行、UI 冒烟测试等），不影响主程序，可当调试参考。

---

## 常见问题

**双击没反应？**
exe 没做数字签名，可能被杀软/Defender 拦了。看 `logs\startup-error.log`，或把整个文件夹加白名单。

**提示「页面自检未找到会话」？**
多半是页面还没加载完或抖音改版了。先 `--dry-run` 跑一次看日志；抖音前端改版就按上一节的选择器表更新。

**登录窗口一闪就没了 / 一直等扫码？**
`--login` 会等 300 秒；超时就重来一次。别在等待期间手动关掉那个窗口。

**发送失败了想看清过程？**
取消勾选「后台静默发送（不弹浏览器窗口）」再执行，就能看到浏览器里的每一步。

**为什么日志里人数和我名单不一致？**
侧栏虚拟滚动每次读到 100 来个会话是正常的；导入弹窗会全量列出来，勾你自己要的就行。

**换了电脑/重装系统还能用吗？**
把 exe 和 `data\profile-default` 一起搬过去可以保登录态；但更省事的做法是新机器上重新扫码登录一次。

---

## 免责声明

本项目仅供个人学习与自用，用于维持与好友的日常聊天火花。

- 使用本工具造成的账号限流、私信受限、封号等后果由使用者自行承担。
- 请勿用于营销群发、骚扰陌生人或任何违反抖音用户协议与当地法律法规的用途。
- 作者与任何平台无关联；如平台方认为本项目不妥，请联系删除。
- 软件按 MIT 协议「原样」提供，不附带任何担保。

---

## License

[MIT](LICENSE)
