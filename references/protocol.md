# workflow-handoff 协议与命令参考

## 数据布局（两层记忆库）

```
工作区库 <workspace>/.workbuddy/workflow/     ← 同一工作流内多模型交接
用户级库 ~/.workbuddy/workflow-user/          ← 同一用户跨工作流长期记忆
├── INDEX.json            {active, workflows:{id:{goal,status,created,updated}}}
├── INDEX.md              人读索引
└── <id>/
    ├── state.json        结构化状态（唯一真相源，含 scope 字段）
    ├── STATE.md          渲染快照（每次写状态后自动重生成）
    ├── events.jsonl      追加式事件流（唯一真相源，一行一个 JSON）
    └── LOG.md            追加式人读日志
```

源码位于 skill 目录 `scripts/wf.py`。
- `resume` / `search` / `list` 默认合并两层；`resume` 末尾列出「其他工作流记忆」及下一步，`resume --wf <id>` 读任意层。
- `init "目标"` 写工作区库；`init "目标" --scope user` 写用户级库。对该库后续操作也加 `--scope user`（库内仅一条时自动选中）。
- 环境变量：`WF_HOME` 改工作区库路径，`WF_USER_HOME` 改用户级库路径，`WF_MODEL` 设默认模型名。
- `--home DIR` 是隔离沙箱：指定后只查该目录，不合并两层（测试用）。
- `switch <id>` 跨库切换且互斥。

## 事件类型（`note --kind`）

| kind | 用途 | 副作用 |
| --- | --- | --- |
| `note` | 普通步骤/事实 | 追加事件 |
| `progress` | 进度变化 | 追加事件 |
| `decision` | 关键决策 | 追加事件 + 写入 state.decisions |
| `blocker` | 阻塞/风险 | 追加事件 + 写入 state.blockers |
| `todo` | 新待办 | 追加事件 + 写入 state.todos |

`decide "文本"` 等价于 `note --kind decision`。

## state 字段

- `goal` 目标；`status` 状态；`progress` 进度（自由文本，如 `3/5`）
- `models` 参与模型列表（自动累积）
- `context` 已确认事实/上下文
- `decisions` 关键决策（勿重复推翻）
- `files` 涉及文件路径
- `todos` 待办（有序）
- `blockers` 阻塞/风险
- `next` 下一步交接提示（最重要）

`--context` / `--decision` / `--file` / `--todo` / `--blocker` / `--done-todo` 用 `|` 分隔多条。
`--clear-blockers` 清空阻塞。

## 完整命令

```
init "目标" [--id slug] [--new] [--status 文本]
resume [--wf id] [--last N]
search "关键词" [--wf id]
note "文本" [--kind note|progress|decision|blocker|todo] [--detail ..] [--tags a,b] [--files p1,p2] [--next ..] [--model ..]
decide "文本" [--detail ..] [--tags ..] [--files ..] [--next ..]
state [--goal ..] [--status ..] [--progress ..] [--next ..] [--context ..] [--decision ..] [--file ..] [--todo ..] [--done-todo ..] [--blocker ..] [--clear-blockers] [--wf id] [--model ..]
list
switch <id>
archive [--status 文本]
help
```

所有命令共享全局参数：`--home DIR`、`--wf ID`、`--model NAME`。

## 推荐的落盘节奏

- 开工：`resume` → 无则 `init`
- 每完成一个可验证步骤：`note`
- 定方案/排除方案：`decide`
- 卡住：`note --kind blocker`
- 进度百分比/阶段：`state --progress`
- 中途停下：`state --next "明确下一步"`
- 彻底结束：`archive --status "已完成"`
- 需要回忆：`search "关键词"`

## 换模型场景示例

模型 A 做完一半：

```bash
python wf.py init "修 login bug" --model A
python wf.py decide "根因是 token 过期未刷新，改 refresh 中间件" --model A
python wf.py note "已改 src/middleware/refresh.js" --files src/middleware/refresh.js --model A
python wf.py state --progress "2/4" --next "补单测并跑 npm test" --model A
```

换到模型 B，B 开工第一件事：

```bash
python wf.py resume
```

得到全部上下文，直接续做，不需要重新分析。

## 跨工作流记忆示例（用户级库）

```bash
# 定一条跨工作流都要遵守的偏好
python wf.py --scope user init "用户偏好：网页不用外部 CDN" --model Hy
python wf.py --scope user decide "所有页面资源内联，不用 CDN" --model Hy
python wf.py --scope user state --next "新项目开工时先确认这条" --model Hy

# 换到另一个工作流，resume 会在「其他工作流记忆」里看到它
python wf.py resume                       # 当前工作流 + 跨工作流记忆列表
python wf.py resume --wf 用户偏好-网页不用-cdn   # 直接读那条记忆
python wf.py search "CDN"                 # 两层全库搜
```

## 与记忆系统的分工

- 本 skill 工作区库：工作流级、细粒度、过程+决策+下一步，工作区内持久化。
- 本 skill 用户级库：同一用户跨工作流的长期记忆（偏好/铁律/通用结论），全工作区可见。
- 工作区 `MEMORY.md` / 日志：跨会话的长期沉淀，按主题蒸馏后的结论。
- `conversation_search`：跨工作区的历史对话全文检索。
- 四者互补：先看本 skill 的 `resume`/`search`，不够再查 `conversation_search`。
