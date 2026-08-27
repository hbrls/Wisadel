# 开发经验总结

本文档沉淀 PLAN-101（维维美桌面客户端）开发过程中验证过的设计决策与技术经验，供后续需求参考。

## UI 框架：QFluentWidgets

- 选型理由：PySide6 生态中唯一的完整 Fluent Design 设计系统（180+ 组件），与现有 Qt Widgets 代码 100% 兼容，迁移成本低。
- 许可注意：社区版 GPLv3，内部使用不触发分发条款；对外分发需购买商业授权、改协议或替换 UI 库。
- 迁移策略：分层变更（入口初始化 → 窗口系统 → 组件替换），布局代码和业务逻辑保持不变。

### 透明窗体方案

`FluentWidget` 自带背景绘制（主题感知、Mica），与 `WA_TranslucentBackground` 冲突。实现窗口全透明需三步：

1. 禁用 Mica：`self.setMicaEffectEnabled(False)`
2. 启用透明背景：`self.setAttribute(Qt.WA_TranslucentBackground)`
3. 设置全透明背景色：`self.setBackgroundColor(QColor(0, 0, 0, 0))`

自绘半透明面板（paintEvent 实现不同 alpha）在全局透明背景下可继续正常工作。

## 状态机与 Container 协作模式

- 使用 `transitions.Machine` 替代手写状态逻辑，消除裸属性和副作用查询。
- 状态机状态 = Episode ID：IDLE（初始）→ episode_id（可执行，可自循环）→ FINISHED（完成）→ IDLE。
- 指令驱动模式：`combo.next()` 返回当前状态作为指令，Container 通过 `_execute_instruction()` 执行；Container 不决策，只执行指令。
- 指令是 Episode ID → 执行 Episode；指令是 FINISHED → 重置状态机、解锁 UI。
- 回调解耦 Container，不抽基类，动态构建 transitions。

## 多实例并行 Run 的 UI 模式

适用于"固定 N 个并行 Run，各自独立执行"的场景（WLoop / ALoop 均验证过）：

- 每个 Run 一个 Container，独立持有自己的 domain 实例、Worker、进度、按钮锁定状态和状态历史。
- Tab/导航切换只影响可见性，不暂停、不销毁、不重置隐藏页面的任务；页面和容器在初始化时创建一次并长期持有。
- domain 的默认浅拷贝会导致跨实例共享 Episode 对象（文件选择互相污染）。需在 UI Container 内为 episodes 创建独立副本，不修改 domain 层：

```python
self.wloop.episodes = [
    Episode(id=ep.id, filename=ep.filename, prompt=ep.prompt, component=ep.component)
    for ep in self.wloop.episodes
]
```

### 运行状态 Badge

- 运行数量是 UI 聚合态，不写入 domain 状态机。
- 每次收到任意子 Container 状态变化后，重新扫描所有 Container 的 `is_running()` 计算数量；不要靠 started/stopped 事件对整数做加减（异常、重复回调会导致计数漂移）。
- Solo（单 Episode）执行不纳入页面级 badge 统计，通过 `_play_active` 标志区分。
- `InfoBadge` 依赖已注册的导航 widget：必须先完成 `addSubInterface`，再建立 badge 更新逻辑；回调中处理 widget 不存在的保护分支。
- badge 首次收到运行信号时创建，之后只更新显示状态，隐藏不销毁以便复用。

### Tab 缺口横线的几何获取

若需在 Container 顶部绘制与选中 Tab 对齐的缺口横线：

- 使用 `TabBar.tabRect(index)` 获取库布局完成后的真实几何，不要写死 `gap_left = tab_width * index`（实际布局受 itemLayout margin、Tab 最小/最大宽度、scrollable、关闭按钮、shadow 等影响）。
- 同步时机：添加完 Tab 后、用 `QTimer.singleShot(0, ...)` 等布局稳定后读取、以及 `resizeEvent` 后重新同步。
- 注意：该方案当时仅完成设计，未落地代码。

## 状态读取与数据模型

- 消除广播，按需读取：组件不持有共享状态副本，通过 `Callable[[], str]` 按需读取；State 只存在于一个地方，替换数据源时组件无需修改。
- Episode 用 dataclass（id + filename + prompt）数组化，替代硬编码字段；UI 层按 episodes 循环渲染。
- Selector 类组件的 `value_changed` 处理顺序：先同步内部 `_file_value`，再向外发出信号，避免内部展示值和实际运行值短暂不一致。

## 跨包导入：隔离加载器模式

- 多 app 共享 packages 时，用 `_agents.py` / `_coders.py` 隔离加载器，通过 `importlib.util.spec_from_file_location` 精确控制加载，不修改 sys.path，保证一个 app 的子模块不被另一个 app 访问。
- 使用方统一 `from _coders import ClassName` 导入；被共享模块自身不感知加载方式。

## 子进程执行（subprocess）经验

- 三层架构：UI 层触发 → QThread 封装（不阻塞 UI）→ 执行层 subprocess.Popen + 线程流式读取。
- 子进程 `stdin=DEVNULL`，避免进入标准输入等待态。
- **偶现卡住的根因**：`iter(stream.readline, "")` 在进程结束后仍可能阻塞——进程退出不代表 stdout/stderr 流立即关闭，尤其 PowerShell 启动的孙进程会继续持有流句柄。`process.poll()` 检测到结束但读取线程仍 `alive=True` 即是此问题。
- 应对方案与权衡：
  1. `process.communicate(timeout=...)`：标准库内部 select/poll，最稳定，但失去实时输出，适合短命令。
  2. 流读取加超时（Unix 用 select，Windows 用 peek）：保留实时性，复杂度高，需处理平台差异。
  3. 进程组管理（Windows `CREATE_NEW_PROCESS_GROUP` + `CTRL_BREAK_EVENT`，Unix `start_new_session=True` + `os.killpg`）：保证子进程树完整清理，作为辅助方案配合 1 或 2 使用。
- 探针逻辑（probe）与命令执行解耦：独立 `probe()` 方法由调用方决定何时调用，避免每次执行都探针。

## 日志（loguru）经验

- kilocode 的 stderr 不代表错误，是其规范输出，应统一用 `logger.info` 并保留 `stdout:`/`stderr:` 前缀区分。
- 模块独立日志文件：在应用层 `logger_config.py` 配置 `logger.add(..., filter=lambda record: record["name"] == "coders.kilocode")`；`record["name"]` 是完整模块路径，`record["module"]` 仅文件名，精确匹配用前者。被过滤的模块自身零配置，直接 `from loguru import logger` 即可，无需 bind 或单例。

## 已知风险（未解决）

- 多个 Run 指向同一工作目录时，可能同时读取/领取同一个任务文件（如 `.context/TASK-*.md`）。当前 UI 层不做任务锁，任务领取的并发语义未解决；后续如做多进程/多 Run 并发，需要单独设计任务领取锁。

## 代码组织与打包约定

- 禁止使用 `__all__`；`ui/` 目录内部样式、颜色等不对外暴露；使用显式导入，不在 `__init__.py` 中 `from .xxx import *`。
- PyInstaller 打包以 packages 为根目录；spec 用 `pathex='.'`；build.bat 用 `cd /d %~dp0` 确保在 spec 目录下执行。
