# Python macOS 跨应用文字输入：需求与实施交接

> updated_by: HBR / Codex - GPT-6
> updated_at: 2026-12-18 11:03:01

## 1. 目的与当前结论

本文汇总用户讨论的需求、已调查的系统机制、当前方案与待验证事项，供 Python 侧 Agent 接手。本文不要求修改 Hub，也不代表跨应用文字输入已经实现。

Python 可以通过 PyObjC 调用 macOS AppKit 和 Accessibility，实现桌面界面、菜单栏开关，以及由手机 HTTP 请求触发的焦点查询与文字写入尝试。核心待验证项是典型目标输入框的 AX 写入能力，不能把“系统提供接口”当成“所有目标均可写入”的证明。

最新决定：先按普通桌面 App 处理，不实现禁止窗口获得焦点的特殊逻辑。用户会告知使用者不要点击悬浮界面；操作过本 App 后，应点击目标输入区域，将焦点放回那里。

## 2. 用户要求与范围

- 功能可以由独立 Python App 承担，不局限于 Backstage Hub。
- 手机通过局域网 HTTP 请求把文字发送到 Mac。
- 用户明确启用后，收到请求才寻找当时具有焦点的输入区域并执行文字写入；用户可以主动停用。
- 不无感监听、拦截或劫持所有键盘输入。“接管”指应用自身的业务启用状态，不是系统授予输入框所有权。
- 严禁读取、写入、暂存、恢复或借助剪贴板完成粘贴。
- “任意位置”指普通意义上的可输入区域，不要求覆盖密码输入或极端场景。
- 典型目标：桌面 Agent 对话输入框、网页 Agent 对话输入框、IDE 代码编辑器、IDE 内 Agent 对话输入框。
- 中文、英文、换行、制表符和前后空白应原样保留；空字符串有效。不 trim、改写或合并。
- 当前目标是输入文字，不包含自动按回车、提交对话或执行代码。
- 不要求持久化、历史记录、自动重试或竞态处理。用户明确表示菜单展开期间不会操作，不为此增加延迟、拒绝或目标锁定机制。

## 3. 界面和焦点：最新方案

### 3.1 当前实施范围

采用 Python + PyObjC + AppKit 构建普通 macOS 桌面 App。界面可以半透明、置顶悬浮，菜单栏提供启用和停用选项。

窗口层级与键盘焦点彼此独立：窗口悬浮在其他 App 上方，不意味着它必然接收键盘输入。但普通 App 可能在启动或显示窗口时主动激活，因此不能仅以“不点击”断言它绝对不会获得焦点。

本阶段接受普通窗口行为。用户完成本 App 操作后，点击目标输入框。后续接收 HTTP、显示文字或更新状态时，代码不要主动激活本 App、要求窗口成为 key window 或把自己切到前台。

菜单“启用/停用”只修改内部 enabled 布尔状态，不调用 NSApplication 的应用激活接口。业务启用与 macOS 应用激活是不同概念。

### 3.2 已调查、当前不要求实现的防抢焦点方案

如果后续需要保证悬浮面板不取得键盘焦点，AppKit 提供以下实际能力：

- 使用 NSPanel 与 NSWindowStyleMaskNonactivatingPanel，避免面板激活所属应用。
- 在 NSPanel 子类中覆写 canBecomeKeyWindow 和 canBecomeMainWindow，返回 False。仅设置 NonactivatingPanel 不保证面板不能成为 key window。
- 设置浮动层级和 hidesOnDeactivate=False，使其他 App 活动时仍显示面板。
- 通过 alphaValue、透明背景或视觉效果实现半透明。
- 纯展示面板可设置 ignoresMouseEvents=True，让鼠标穿透。
- 使用不要求取得焦点的显示方式，避免 makeKeyAndOrderFront 等调用。
- 菜单栏可用 NSStatusBar、NSStatusItem、NSMenu 实现。

LSUIElement / accessory 适合不显示 Dock 图标的菜单栏 App，但自身不保证窗口不会激活应用。LSBackgroundOnly / prohibited 不适合需要创建窗口的方案。

菜单展开时系统要处理菜单的鼠标和键盘操作，不能声称原编辑器仍不间断接收键盘。用户已排除此使用场景，当前不处理这一问题。

## 4. 核心机制：找到目标与所谓接管

Accessibility 没有“获取某个输入框的独占所有权”或“把输入框接管给 Python”的通用接口。可实施机制是明确的业务开关，加上请求到达时的焦点查询和针对目标元素的写入。

请求路径：

1. 检查 enabled；停用时不执行跨应用写入，不报告输入成功。
2. 检查 Accessibility 授权。
3. 调用 AXUIElementCreateSystemWide() 创建系统级 AX 对象。
4. 读取 kAXFocusedUIElementAttribute，得到当前焦点元素的 AXUIElementRef；必要时读取 kAXFocusedApplicationAttribute 辅助诊断。
5. 查询目标角色、子角色和支持的属性，检查所需写入是否可用。
6. 对明确支持的目标执行写入并检查 AX 返回值。
7. 显示成功或具体失败原因。收到请求、找到焦点均不等于写入成功。

获取的是 Mac 执行 AX 查询时的焦点，不是手机点击按钮那一瞬间的焦点。HTTP 请求可以直接触发这一过程，不要求本地再次点击；AX 调用没有必须由本地鼠标或键盘事件触发的限制。

不需要持续轮询或全局监听每次按键。每次启用状态下收到请求，读取一次焦点即可。不要沿用“启用时捕获并永久锁定输入框”的方案。

## 5. 写入机制：插入与整体替换必须区分

优先验证 kAXSelectedTextAttribute 是否可写：通过 AXUIElementIsAttributeSettable 检查，再调用 AXUIElementSetAttributeValue。目标支持时，写入选中文字属性用于替换选区；没有选区时能否准确在光标位置插入，必须实测。

kAXValueAttribute 写入通常表示设置整个控件的值，不能等同于光标插入。不得在插入失败后静默替换整个 IDE 文档、富文本内容或聊天草稿。

无授权、没有可用焦点、目标不支持属性、属性不可写、元素失效和 AX 写入失败，都应给出明确失败。不得返回虚假成功，不得自动改用剪贴板。

AXUIElementRef 可以持有，但不是永久稳定的输入框标识。页面或 App 重建元素后，引用可能失效。本阶段每请求重新查询，不增加生命周期跟踪系统。

## 6. Python 接口和线程安排

| 能力 | Python 侧接口来源 |
| --- | --- |
| 窗口、菜单栏、透明度、主事件循环 | pyobjc-framework-Cocoa，导入 AppKit |
| AX 查询、属性读写、授权检查 | pyobjc-framework-ApplicationServices，导入 ApplicationServices 或 HIServices |
| 后台 HTTP 接收 | Python HTTP 服务，与 AppKit 主事件循环协调 |

调查时本机 Python 为 3.13.1，未安装 objc、AppKit、ApplicationServices。已核对 PyObjC 上游测试与包元数据，确认相关 AX 函数和常量有 Python 绑定；没有安装依赖或执行实际跨应用写入。后续实施时重新检查环境，不把这些记录当成固定版本要求。

AppKit 主事件循环运行在主线程，HTTP 服务可以运行在后台线程。UI 更新调度回主线程，HTTP 与 AX 操作明确传递结果。不能笼统声称所有 AX 调用都必须在主线程执行。

先以 Python 运行原型，后续可打包为 macOS .app；打包工具、签名方案尚未确定。

## 7. 权限和诊断

跨应用 AX 操作需要用户在 macOS“系统设置 → 隐私与安全性 → 辅助功能”中授权。使用 AXIsProcessTrusted 或 AXIsProcessTrustedWithOptions 检查。Python 无法绕过授权，也不应以 root 运行代替授权。

权限对应实际执行宿主或打包应用身份。终端运行原型与最终 .app 的授权对象可能不同，需要分别验证。首次授权是本地配置，手机请求不能代替。

当前纯 AX 方案无需因为“读取焦点”而额外申请键盘输入监控权限。若未来改变机制，应依据实际接口重新判断。

诊断信息建议包含授权状态、enabled、目标 App、AX 角色/子角色、属性是否可写、AX 错误码和结果；默认不打印收到的完整私人文字。

## 8. 兼容性调查：依据与限制

已核对本机 SDK 中 NSWindow、NSPanel、NSStatusItem 声明与 Apple canBecomeKey 文档；已核对 PyObjC 上游 AX 测试对焦点读取、属性检查、设置和授权函数的绑定支持。

目标编辑器源码调查只提供线索：

- WebKit 的 macOS AX 实现包含选中文字设置路径，仍需验证实际网页和控件。
- Chromium 存在相关 setter 与部分动作路径，但所查浏览器内容动作处理不能证明通用选区写入可用。不能只看到 setter 就断言 Chrome 或 Electron 支持。
- Chromium 部分表单赋值路径会派发 input/change 事件，但整体赋值与光标插入语义不同，富文本模型及撤销行为待实测。
- VS Code 可能使用隐藏 textarea 或 Native EditContext，AX 暴露文本未必是完整文档。代码编辑器与内置 Agent 输入框须分别验证。

源码来自调查时上游版本，不等于本机安装版本。尚未对实际 Agent、网页或 IDE 做 AX 写入测试，也未完成手机 HTTP 到输入框的端到端联调。

## 9. 其他机制的讨论结论

优先 Accessibility，不先开发输入法。InputMethodKit 路线意味着安装并启用一个独立输入法，通过输入法客户端会话提交文字；不是任意增强现有输入法，也不是不切换输入源就能直连所有控件。

IMKServer、IMKInputController、IMKTextInput 确实存在，但远程异步提交原型未验证，不能表述为已跑通的备选。

焦点变化通知也有系统支持：AXObserver 订阅目标进程通知并接入 CFRunLoop，NSWorkspace 提供应用切换通知。系统级 AX 对象不能直接作为通用通知订阅源。本阶段每请求查询一次足够，不实现观察机制。

## 10. 现有 Hub Typing 与 Python 的边界

用户已说明上游实现了 Hub Typing，不重复实现。最终协议覆盖早期 /type、yanxi-host 和端口可配置等提案：

- 固定监听 0.0.0.0:20080，自动计算局域网 IPv4，不提供 HOST、PORT 或展示 IP 配置。
- Typing 页面右侧展示普通二维码，直接编码 UTF-8 JSON，例如：

    {"type":"Backstage Hub Typing","version":1,"baseUrl":"http://192.168.1.3:20080"}

示例 IP 需替换为实际计算结果；baseUrl 不带路径、查询参数、片段或末尾斜杠。

- GET /ping：HTTP 200，响应 {"code":0,"message":"ok"}。
- POST /typing，Content-Type: application/json，请求体 {"text":"需要发送的文字"}。
- text 必须是字符串，空字符串有效，空白和换行原样保留。
- 成功为 HTTP 200 且 code === 0；失败为非 2xx、非零 code 和 message；data 为空则省略。
- 无鉴权、无页面或 HTTPS 重定向。
- Hub 显示本次文字，新消息替换旧消息，不保留历史。Hub 接收成功不证明其他 App 输入成功。

Python 独立接收手机请求，还是由 Hub 转交，尚未确定。不要自行修改 Hub、增加转发或确定 Python 端口及手机新协议。若使用独立服务，需要落实监听地址、端口、扫码信息和响应语义；不能同时占用 Hub 已监听的 20080。

## 11. Python 侧后续验证和交付

先验证 AX 最小能力，再接界面和 HTTP：

1. 检查真实运行身份的辅助功能授权。
2. 用户聚焦目标输入框，读取 AX 焦点，记录 App、角色和相关属性可写性。
3. 分别验证光标插入与选区替换，覆盖中文、换行、制表符、前后空白和空字符串。
4. 对四类典型目标逐项记录：是否找到正确元素、是否支持所需写入、结果是否一致、目标自身是否识别编辑。
5. 接入普通悬浮界面、菜单栏 enabled 开关和后台 HTTP；更新界面不主动激活窗口。
6. 手机请求到达时实时查询焦点，执行 AX 写入并验证响应；停用时不跨应用写入。
7. 验证无授权、不可写和写入失败时返回明确结果，不报告虚假成功。

交付列出实际测试的 App、浏览器及 IDE 版本、控件类型、成功与失败情况和待验证问题。一个普通文本框的成功不能替代其他目标的兼容性验证。全程不使用剪贴板。

## 12. 参考资料

- [Apple：非激活面板样式](https://developer.apple.com/documentation/appkit/nswindow/stylemask-swift.struct/nonactivatingpanel)
- [Apple：窗口能否成为 key window](https://developer.apple.com/documentation/appkit/nswindow/canbecomekey)
- [Apple：NSPanel](https://developer.apple.com/documentation/appkit/nspanel)
- [Apple：NSStatusItem](https://developer.apple.com/documentation/appkit/nsstatusitem)
- [Apple：AXUIElement](https://developer.apple.com/documentation/applicationservices/axuielement)
- [PyObjC 文档](https://pyobjc.readthedocs.io/)
- [PyObjC ApplicationServices 源码](https://github.com/ronaldoussoren/pyobjc/tree/main/pyobjc-framework-ApplicationServices)
