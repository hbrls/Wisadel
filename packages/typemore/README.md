# TypeMore

TypeMore 是本地 macOS 菜单栏应用：在同一个进程中运行 PySide6 菜单栏界面和 FastAPI 服务，手机通过局域网请求向 Mac 当前焦点输入元素写入文字。

应用已实现，用户已反馈重新构建、启动及实际输入验证通过，并持续通过对话测试输入链路。该结果覆盖已测试的运行方式与目标，不代表所有控件、字符和升级场景均已验证。Agent 的本轮审查仅进行静态检查，不安装依赖、不访问虚拟环境、不运行 Python、自动测试、AX 诊断或 PyInstaller；后续运行验证由用户在 PyCharm 管理的环境中完成。

## 1. 使用边界

- 每次启动默认启用文字输入，可以在菜单栏手动停用；每次实际输入前重新检查辅助功能授权，停用文字输入不会停止 `/connect`。
- 普通目标通过 `kAXSelectedTextAttribute` 写入；Qoder 的 `Send task message` 输入框使用 `AXValue` 末尾追加并回读校验；Codex 的 `Work with Codex` 输入框使用只发送 `keyDown` 的 UTF-16 CGEvent。不使用剪贴板、模拟提交、自动重试或焦点轮询。
- 请求层接受空字符串，保留中文、换行、制表符及前后空白，不做 trim。实际行为取决于适配器：通用路径写入选中文字属性，Qoder 在末尾追加，Codex 当前明确拒绝空字符串；不能把三者描述为同一条写入路径。
- 无鉴权，仅用于可信局域网；当前不包含 HTTPS、配对、网页或 Hub 转发。

## 2. 安装与运行

在 PyCharm 管理的虚拟环境中安装：

```bash
cd packages/typemore
python -m pip install -r requirements.txt
```

从应用目录运行：

```bash
python main.py
```

也可以从仓库根目录按文件路径启动 `packages/typemore/main.py`。PyCharm 运行配置应将 `packages/typemore` 设为源码根，并保持模块导入路径与应用入口一致。

启动后仅显示 TypeMore 单色菜单栏图标，不创建常驻主窗口，不显示 Dock 图标。菜单提供启用/停用、辅助功能授权、关于和退出；“关于”窗口按需创建、关闭销毁。源码运行通过 accessory 激活策略隐藏 Dock，打包产物同时设置 `LSUIElement=True`。操作 TypeMore 后，需要自行点击目标输入框恢复焦点。

终端或 Python 解释器运行时的授权身份与最终 `TypeMore.app` 不同，应分别授权。菜单一经用户主动选择“辅助功能授权”才会请求系统提示；HTTP 请求不会弹出授权提示。

启动和每次展开菜单时静默查询系统，菜单显示“辅助功能授权（已授权）”或“辅助功能授权（未授权）”，该项始终可点击。输入完成及启用、停用等状态更新也刷新菜单显示。不保存共享授权缓存；每次实际输入在原生入口重新检查系统授权，界面文字不参与输入决策。“关于”不查询或展示授权状态；完成系统授权后重新展开菜单即可看到最新结果。

## 3. AX 最小能力诊断

先在 PyCharm 环境中运行：

```bash
cd packages/typemore
python -m native.diagnose_accessibility
```

按提示输入诊断文字，在 3 秒内点击目标并设置光标或选区。直接回车可验证空字符串。诊断不会自动请求授权、读取剪贴板或提交文字。

每个目标至少分别验证光标插入和选区替换，并检查编辑器是否识别修改。2026-12-19 已通过真实 `/typemore` 请求记录以下结果，未记录项目仍需继续验证：

| 目标类别 | 实际应用与版本 | AX 角色与可写属性 | 插入 | 替换 | 换行与编辑器识别 |
| --- | --- | --- | --- | --- | --- |
| 桌面 Agent 对话输入框 | Qoder，版本待记录 | AXTextArea，AXValue 追加并回读校验 | 已成功，截图确认 | 不支持，选区不可设 | 待验证 |
| 桌面 Agent 对话输入框 | ChatGPT Codex，版本待记录 | AXTextArea，CGEvent UTF-16 keyDown | 中文已成功 | 全选替换已成功 | 换行待验证；当前代码拒绝空字符串 |
| 网页 Agent 对话输入框 | 待用户记录 | 待验证 | 待验证 | 待验证 | 待验证 |
| IDE 代码编辑器 | Sublime Text，版本待记录 | 返回 AXWindow，AXSelectedText 不支持 | 失败，AXError -25205 | 待验证 | 待验证 |
| IDE 内 Agent 输入框 | 待用户记录 | 待验证 | 待验证 | 待验证 | 待验证 |

操作 TypeMore 菜单后须重新点击目标输入框，仅激活窗口不保证恢复 AX 焦点。AX 返回成功不等于所有编辑器内部模型都正确更新；各适配器的技术约束和写入验证方式见 `native/qoder_adapter.py`、`native/codex_adapter.py` 中的 docstring。

## 4. 扫码连接

HTTP 服务监听 `0.0.0.0` 和系统分配的随机端口。关于窗口只在菜单触发时创建，关闭即销毁；重复打开不会创建多个实例。窗口显示服务状态、最近结果和扫码连接信息，打开期间每 5 秒重新枚举地址，服务未就绪或地址失效时清除二维码。

当前代码生成的二维码 UTF-8 JSON 使用固定连接类型和嵌套负载：

```json
{"type":"typemore.connect","payload":{"baseUrl":"http://192.168.1.3:53127"}}
```

这与早期“只含 baseUrl”的要求存在差异。本轮按保持当前方案的范围记录实际行为，不修改已在使用的协议，也不将这项实现差异表述为用户曾明确确认的新需求；后续如需调整，先核对手机端。

示例地址必须替换为真实运行信息，`baseUrl` 不包含路径或尾斜杠。自动选择活动 Wi-Fi 或以太网地址并降低虚拟、VPN、隧道接口优先级，但候选地址不代表已确认手机可达，必须用手机同局域网 `/connect` 实测。手机解析二维码后调用 `POST /connect` 完成连接检查。

请求契约：

- `POST /connect` 返回 `{"code":0,"message":"ok"}`，不要求启用文字输入或已获得 AX 权限。
- `POST /typemore` 使用 `application/json`，请求体为 `{"text":"文字"}`；允许媒体类型携带 charset。
- 输入成功返回 HTTP 200 和 `{"code":0,"message":"ok"}`；失败使用非 2xx、非零 `code` 和具体 `message`。
- 业务、路由和未处理异常使用 `code`、`message` 响应，不向客户端返回异常堆栈。请求参数校验仍使用 FastAPI 默认的 422 `detail`，可能包含校验输入；媒体类型限制和统一校验响应属于此前暂缓项，不能把它们写成已经实现。

## 5. 构建 bundle

用户在 PyCharm 环境运行：

```bash
cd packages/typemore
./build-mac
```

产物为 `dist/TypeMore.app`，Bundle identifier 为 `com.lisitede.typemore`，可执行文件和显示名称均为 TypeMore。当前仅面向本机架构，不承诺 universal2、公证或跨系统版本兼容。

应从 Finder 双击最终安装位置的产物，以菜单查询结果判断是否需要辅助功能授权。移动、重建或重新签名可能影响 TCC 识别。构建失败时只按实际缺失项补充 PyInstaller hidden imports 或 hooks。

### 5.1 当前决定：继续简单构建

不采用本地自签名或现有开发证书，不增加证书签名步骤。保留 `build.spec` 中的 `codesign_identity=None` 和 `entitlements_file=None`，继续通过现有 `./build-mac` 构建，不接入公证或发布流程。

这里的“不使用证书签名”仍包含 PyInstaller 默认的 ad-hoc 签名：它不使用钥匙串中的证书或私钥，且是 Apple Silicon 构建正常加载二进制所需的默认处理。不能把产物描述为完全无签名，也不应为了避免证书签名而关闭这项默认行为。

当前方案不保证重建后沿用辅助功能授权。每次替换产物后查询系统；若显示未授权，则在系统设置中重新授权，必要时移除旧条目后重新添加最终安装位置的 `TypeMore.app`。不能仅凭列表中已有同名且开启的条目判断新构建已获授权，也不能断言每次构建一定失效。PyCharm 源码调试与 bundle 运行的授权身份应分别检查，不能用调试成功代替 bundle 验证。

### 5.2 稳定本地签名身份调查：仅记录，当前不采用

macOS 的代码身份可以通过指定要求（designated requirement，DR）识别后续版本，并非所有授权都简单绑定每次构建的代码哈希。ad-hoc 签名无法提供与长期复用证书相同的稳定签名身份；但固定 bundle identifier 或应用名称也不足以保证 TCC 沿用授权。各系统子系统有各自的验证政策，Apple 的通用代码签名说明不能直接当作 TypeMore 辅助功能授权升级行为的保证。

不购买 Apple Developer 会员，也可以在本机创建代码签名用途的自签名证书，并在后续版本中复用同一证书及私钥；重新创建同名证书不等于保留同一身份。yabai 的公开流程提供了这种本地使用案例，但不能直接套用到包含 Python、Qt 和动态库的 TypeMore bundle。

尤其不能直接把此前描述的自签名证书填入当前 PyInstaller 的 `codesign_identity`：PyInstaller 官方说明，指定该参数会启用 hardened runtime，要求有效的 Apple 颁发代码签名证书；自签名证书可能因 Library Validation 导致动态库加载失败。因此，“创建本地自签名证书并指定该参数即可”的方案不适用于当前默认构建流程。若未来重新考虑，需要另行设计和验证完整 bundle 的签名、动态库加载及权限行为，本轮不实现。

本地自签名方案尚未在 TypeMore 中实测。即使未来接入，也应在首次授权后，用内容不同的第二次构建替换产物，同时验证系统查询仍为已授权及实际输入成功；目前不承诺升级可以保留 TCC 授权。

调查依据：

- [Apple 关于自签名身份、指定要求和子系统验证政策的说明](https://developer.apple.com/library/archive/technotes/tn2206/_index.html)。
- [PyInstaller 关于默认 ad-hoc 签名、hardened runtime 与自签名证书限制的说明](https://pyinstaller.org/en/stable/feature-notes.html#macos-binary-code-signing)。
- [yabai 使用自签名证书并在升级时复用的公开流程](https://github.com/asmvik/yabai/wiki/Installing-yabai-(from-HEAD))；仅作为证书复用案例参考，不采用其其他系统集成方式。

### 5.3 辅助功能列表中的显示名称

系统设置中的辅助功能条目没有供应用单独设置名称的公开 AX 接口。应用可在构建前设置 `CFBundleDisplayName`、`CFBundleName` 等名称元数据，例如显示名称带版本号，但系统可能缓存旧名称或使用 bundle 文件名，不能保证只改一个字段就更新已有条目。`CFBundleShortVersionString` 不会自动拼接进授权列表名称；Python 源码运行的宿主名称也不能通过这些 bundle 字段改变。版本标签用于辨认，不代表当前构建已获授权；以 TypeMore 菜单实时系统查询为准。本轮未改动既定应用名称或签名配置。

## 6. 日志与资源

诊断日志使用 Loguru 输出到终端和 `~/Library/Logs/TypeMore/typemore.log`，单文件达到 1 MB 后轮转，保留 10 天。日志记录生命周期、端口、权限、目标 PID、AX 角色、错误码和结果，Uvicorn 日志也统一接入 Loguru。按调试要求，`/typemore` 会以 JSON 转义形式记录完整输入文字，换行和制表符分别显示为 `\n`、`\t`；日志可能包含私人文字，请注意保护，目标文本仍不记录。

`assets/typemore-tray.svg` 是透明背景的单色菜单栏图标，通过 `QIcon.setIsMask(True)` 标记为模板，由 macOS 根据菜单栏外观调整显示颜色。`assets/typemore.svg` 保留为应用图标资源，`assets/typemore.icns` 用于 Finder 中的 bundle 图标。

## 7. 待用户手工验收

- 启动后无常驻窗口、无 Dock 图标，菜单栏图标在浅色、深色及菜单选中状态下清晰可见。
- 启动及展开菜单时，“辅助功能授权”括号中的结果与当前系统查询一致，已授权时该项仍可点击；系统中修改授权后重新展开菜单会刷新结果。关于窗口不展示或查询授权状态。
- 关于窗口重复打开、关闭销毁和再次创建，不影响菜单栏、HTTP 或业务开关；关闭最后一个窗口后应用继续运行。
- 手机实际 `/connect`、动态端口、地址变化后的二维码同步，以及多网卡选择诊断。
- 初始默认启用、手动停用后拒绝输入、撤销授权、无焦点、不可写和目标退出等失败行为。
- 中文、英文、换行、制表符、前后空白、空字符串的插入与替换。
- 通过菜单栏“退出”结束应用；关于窗口关闭仅销毁窗口。
- 最终 bundle 无外部 Python 可启动，授权后完成手机到四类目标的端到端验证。

## 8. 整体代码审查记录

本轮覆盖入口、控制器、共享状态、FastAPI/Uvicorn、地址与二维码、AX 查询和适配器、菜单及临时窗口、日志与构建配置。只更新文档，不修改源码、依赖或架构。测试对话中的随口内容不作为需求，不摘录进文档；删除与产品使用无关的本机证书清单，保留此前明确要求的通用签名调查及“不采用”决定。

### 8.1 重点复核结果

| 检查项 | 当前代码与结论 |
| --- | --- |
| 打包后重复启动 | `main.py` 在导入 Qt、控制器及初始化日志前调用 `multiprocessing.freeze_support()`。Loguru 的 `enqueue=True` 涉及 multiprocessing 队列及其辅助进程；缺少 frozen 子进程分流可导致再次执行应用入口。当前 Uvicorn 是单线程包装的单个服务，没有开启 reload 或多 worker，不能把普通线程启动本身解释为无限重启原因。修复路径仍保留；用户已反馈重建验证通过 |
| 重启后 AX 冷启动 | `native/accessibility.py` 先查 AX 焦点，必要时通过 `NSWorkspace.sharedWorkspace().frontmostApplication()` 取得前台 PID，尝试启用 `AXEnhancedUserInterface` 后重新查询。已不再错误调用 `NSRunningApplication.frontmostApplication()`；不缓存上次进程的焦点元素。该机制重建目标 AX 查询条件，不是恢复或保存 TCC 授权 |
| App 专用适配 | 从 AX 元素取得 PID，再解析所属 bundle ID，仅在 `com.qoder.app`、`com.openai.codex` 各自选择对应适配器；角色和描述检查仅用于识别该应用内部控件，不跨应用按描述匹配 |
| 授权与界面 | 启动、展开菜单及状态更新静默查询；实际写入在原生入口复查；菜单点击才请求授权提示。没有共享授权缓存。关于窗口自身不查询或展示授权状态。启用操作的检查与菜单显示检查用途不同，不构成写入决策缓存 |
| 线程与窗口 | Qt 持有唯一 GUI 事件循环，HTTP 同进程后台运行；输入结果通过控制器的 Qt 信号回到界面。仅用户打开关于时显式激活窗口；后台输入结果不会调用窗口激活。窗口关闭停止其定时器并销毁，不结束应用 |
| 日志与打包 | 资源不依赖启动目录；窗口模式允许 stderr 不存在，文件日志保持可用；构建不指定证书，不执行额外证书签名。AX 失败记录 reason、AXError 和目标诊断；当前原生失败统一 500 的设计保留，未授权仍为 403 |

### 8.2 审查边界与保留事项

在用户已明确的范围内，未发现新的高优先级代码问题；静态审查不能替代实际运行验证。Codex 以 AXValue 发生变化作为确认、Qoder 仅末尾追加、HTTP 退出与异常状态展示，以及请求参数校验，均属于此前明确暂缓的事项，本轮不修改。不增加极端输入、焦点竞态或并发场景的处理，也不重做架构。

本轮修正文档中与源码不符的空字符串说明、默认错误响应及旧交接方案；二维码结构差异单独记录，未擅自修改协议。仓库当前未发现 TypeMore 自动测试文件，不能声称已经运行或通过自动回归测试。后续手工验收按第 7 节逐项记录，不因对话能够正常回复而推定所有目标或模式均通过。
