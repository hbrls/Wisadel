# 当前任务：TypeMore 整体代码审查与交接

## 1. 当前决定与任务边界

应用已经实现，用户反馈重新构建、启动及实际输入验证通过，并继续在 PyCharm Debug 模式下进行对话输入测试。当前方案可行，本轮只进行整体静态代码审查和文档更新，不修改源码、依赖、构建配置或整体架构。

测试对话中的随口内容和旁边杂音不作为需求，不摘录到交接文档。不能凭测试聊天新增功能，也不能把已明确的产品决定自动撤销。本轮清理应用 README 中与产品使用无关的本机证书清单，保留此前明确要求的通用签名调查和不采用决定。

当前源码是实现事实依据，[应用 README](../packages/typemore/README.md)记录使用方式、协议、兼容性及完整审查结论。[Typing.md](Typing.md)仅保留早期调查背景，其中 AppKit 窗口、固定端口、旧接口和旧二维码不再作为当前实施指令。本文替换早期实施方案，避免其他 Agent 根据过时方案重新实现或改回旧行为。

## 2. 仓库执行约束

- 当前环境为 macOS。每次开始工作重新读取最新 AGENTS.md、README.md 和 DEVELOPMENT.md，不依赖会话缓存。
- 写入仓库的 Markdown 使用中文。
- Python 环境由用户通过 PyCharm 管理；Agent 不访问虚拟环境，不安装或更改依赖，不用系统 Python 替代，不执行 Python、pytest、AX 诊断或 PyInstaller。
- Agent 可以静态读取代码、检查 shell 脚本及文档格式；运行、测试与构建由用户完成。
- 不访问 DEVELOPMENT.md 列出的历史目录，不修改 Hub 或其他应用。
- 现有工作区包含之前的代码修改；本轮不回滚、不重写这些改动，不将其误报为本轮实现。

## 3. 固定命名

| 项目 | 当前值 |
| --- | --- |
| 目录与模块 | packages/typemore、typemore |
| 产品及显示名称 | TypeMore |
| bundle 文件名 | TypeMore.app |
| Bundle identifier | com.lisitede.typemore |
| Qt organizationName | com.lisitede.typemore |
| Qt applicationName / applicationDisplayName | TypeMore |
| CFBundleName / CFBundleDisplayName | TypeMore |
| 可执行文件名 | TypeMore |
| 输入业务服务 | services/typemore_service.py 中的 TypeMoreService |

当前 build.spec 显式设置 CFBundleVersion 为 1，没有增加版本递增机制；版本号不是辅助功能授权身份，不给系统辅助功能条目自动附加版本。

## 4. 当前实现与职责

| 位置 | 职责 |
| --- | --- |
| main.py | 最前调用 freeze_support，初始化日志与单实例锁，创建 QApplication，设置 accessory 激活策略，启动控制器与 Qt 主循环 |
| app_controller.py | 组装菜单、输入服务与 HTTP；管理临时关于窗口；将输入完成信号转为 UI 更新；处理退出请求 |
| app_state.py | 使用锁保护业务状态和连接快照；启动默认 enabled=True，不持久化，不缓存授权状态 |
| services/http_app.py | FastAPI 工厂；POST /connect 和 POST /typemore；同步等待输入结果后返回 |
| services/http_server.py | 绑定 0.0.0.0:0，把同一个 socket 交给后台 Uvicorn；单服务，不启用 reload 或多 worker |
| services/connection_info.py | QtNetwork 枚举活动 IPv4、稳定排序候选、生成当前二维码负载与矩阵 |
| services/typemore_service.py | 检查业务可用性、调用原生输入、映射结果并发出完成通知 |
| native/accessibility.py | 每次写前查询授权，读取焦点，必要时启用 AXEnhancedUserInterface，选择 App 适配器或通用写入 |
| native/ax_common.py | AX 属性和错误处理；从元素 PID 解析所属应用 bundle ID；结构化输入结果 |
| native/qoder_adapter.py | 仅匹配 com.qoder.app 内指定控件，AXValue 末尾追加并严格回读校验 |
| native/codex_adapter.py | 仅匹配 com.openai.codex 内指定控件，发送 UTF-16 keyDown 并回读变化；当前拒绝空字符串 |
| ui/system_tray.py | 单色模板图标、启用/停用、辅助功能授权状态、关于和退出 |
| ui/scan_window.py、ui/layout_connection_info.py | 临时关于窗口，展示服务、最近结果及连接信息；窗口打开期间每 5 秒刷新地址 |
| logger_config.py、resources.py | 终端与用户目录日志、打包资源定位 |
| build-mac、build.spec | 现有 PyInstaller 本机架构 bundle 构建 |

只有一个 Qt GUI 主事件循环，不另起 AppKit 事件循环。PyObjC 调用 AppKit 仅用于系统集成和应用身份等功能，窗口仍由 PySide6 创建。应用没有常驻主窗口、圆形 Logo 悬浮层、拖动或单击交互，不显示 Dock。关于窗口关闭销毁，菜单栏和 HTTP 继续运行。

## 5. 当前接口与输入边界

- POST /connect 返回 HTTP 200 和 {"code":0,"message":"ok"}，不依赖输入开关或授权。
- POST /typemore 接收 JSON 对象中的严格字符串 text，等待原生输入结果，不提前报告成功。
- 当前二维码为 {"type":"typemore.connect","payload":{"baseUrl":"http://IP:端口"}}。这与早期只含 baseUrl 的要求存在差异；本轮记录现状，不擅自修改手机已在使用的协议，也不把差异追认为用户明确确认的需求。后续调整前先核对手机端。
- 成功为 200/0；停用为 409/2001；未授权为 403/2002；其余可识别原生失败统一为 500/2006，message 与日志保留原因；服务不可用为 503/3001，未处理内部异常为 500/9000。
- 请求校验使用 FastAPI 默认 422 detail，尚未统一为业务响应；不将旧方案中的 415 和自定义 422 当成已经实现。
- 不使用剪贴板，不自动提交，不增加全局键盘监听、焦点观察器、输入自动重试或持久化。用户操作菜单后自行点击目标输入框恢复焦点。
- 通用路径写 AXSelectedText；Qoder 只追加、不提供选区替换；Codex 当前空字符串不支持。请求字符保持原样，但不能宣称所有适配器语义相同或所有目标均兼容。

## 6. 辅助功能与两个历史问题复核

### 6.1 授权查询

启动时查询；菜单 aboutToShow 时查询；输入完成和启用、停用等状态更新时查询。菜单显示辅助功能授权（已授权/未授权），该项始终可点击。菜单操作才调用带 prompt 的授权 API；HTTP 不弹系统提示。

实际写入在原生入口再次调用 AXIsProcessTrusted，不使用界面文字决策，也不共享缓存。启用输入时另有静默检查。关于窗口本身不查询或显示授权状态；从菜单进入关于时发生的菜单查询不是关于窗口轮询。

源码 Debug 与 bundle 的实际授权身份分别验证；应用名称和固定 bundle ID 不能单独保证构建替换后沿用 TCC 授权。

### 6.2 无限重启

当前 main.py 在其他应用导入和日志初始化前调用 multiprocessing.freeze_support，保留 frozen 辅助进程分流。Loguru enqueue=True 涉及 multiprocessing 队列和辅助进程；未分流时可能重新进入应用入口，形成重复启动。普通 Uvicorn 后台线程本身不是自动重启机制，当前也没有 reload 或多 worker。

用户已经重新构建验证通过，本轮静态确认修复仍在。没有重新构建或复现历史故障，不把这一结论扩大为所有退出、崩溃场景均已验证。

### 6.3 重启后的 AX 查询

AX 焦点不可用或通用属性不可写时，当前代码尝试启用 AXEnhancedUserInterface 后重新查询。AX 无法提供前台应用时，通过 NSWorkspace.sharedWorkspace().frontmostApplication() 获取 PID，不再调用错误的 NSRunningApplication.frontmostApplication()。每次请求重新创建系统 AX 对象并解析焦点，不复用上次进程的引用。

这处理目标应用 AX 树的冷启动条件，不是恢复 TCC 授权；两类问题应分别诊断。用户实际输入验证与当前修复路径一致，尚不能由静态检查证明所有目标应用都支持 AXEnhancedUserInterface。

### 6.4 App 适配器

从焦点元素的 PID 解析 bundle ID 后按字典选择适配器，再检查该 App 内部的角色和描述。不跨应用按描述 pattern 搜索。当前结构符合面向具体 App 适配的要求，不改架构。

## 7. 构建与日志决定

继续现有 ./build-mac；codesign_identity=None、entitlements_file=None，不使用本地自签名或现有开发证书，不额外执行证书签名。PyInstaller 默认的 ad-hoc 处理保留。通用签名调查及 PyInstaller hardened runtime 限制见 README，不将调查变成接入任务。

默认输入请求按现有调试要求记录 JSON 转义后的完整文字；目标原有文本不写入日志。日志位于 ~/Library/Logs/TypeMore/typemore.log，1 MB 轮转，保留 10 天。测试对话的内容不应被整理为需求或写入交接文档，本轮不读取或清空运行日志。

## 8. 审查结论与后续验收

在当前用户约定范围内，静态审查未发现新的高优先级代码问题。入口分流、AX 冷启动回退、按应用选择适配器、授权查询和 Qt 界面更新路径均已复核。未发现剪贴板调用、自动提交、额外 AppKit 主循环或后台提前返回成功。

此前明确暂缓的 Codex 成功判定、Qoder 追加语义、HTTP 优雅退出与服务异常状态展示、请求校验不在本轮修改范围。不处理极端情况或竞态，不因旧设计文档而重新启用这些任务。原生失败统一 500 是保留设计，日志已经包含原因及 AX 错误等诊断。

当前未发现 TypeMore 自动测试文件，未执行 Python、pytest、构建或 AX 诊断。用户已反馈的成功仅覆盖实际测试；后续以 README 手工验收项记录菜单与临时窗口、授权变更、最终 bundle、手机连接和各目标字符行为。能正常聊天可证明该次输入与发送路径可用，不能据此推定全部模式和目标通过。

本轮修改仅限本文件和应用 README；不修改整体架构，不按测试闲聊新增产品任务。
