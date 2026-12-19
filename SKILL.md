---
name: workflow-handoff
description: '跨模型 + 跨工作流记忆交接：同一工作流中途换模型/换会话/开新对话时，让新模型立刻读回前序流程、关键决策、涉及文件、待办与下一步；同一用户跨工作流也能接续长期记忆。开工先 resume，换模型先 resume，收尾先交接。触发词：换模型、接着做、继续之前、之前做到哪、工作流交接、跨工作流记忆、断点续做、不要从头、上下文丢了、接手、resume、search 历史记录。'
description_zh: '跨模型工作流交接：换模型后秒级恢复之前模型的工作记录与下一步。'
description_en: 'Cross-model workflow handoff: instantly resume prior model progress, decisions, files, and next steps.'
version: 1.0.0
agent_created: true
tags:
  - workflow
  - handoff
  - cross-model
  - resume
  - memory
display_name: '跨模型工作流交接'
display_name_en: 'Workflow Handoff'
visibility: 'public'
---

# Skill: workflow-handoff（跨模型工作流交接）

> 解决：工作做到一半换模型，新模型忘了前序流程、关键决策、改过哪些文件，从头摸索；
> 同一用户不同工作流之间也常常重复踩坑、重复定同一条偏好。
> 机制：把记忆写成**两层文件**（不随会话/模型切换丢失），新模型一条命令读回完整交接包 + 其他工作流记忆。
> - 工作区库：同一工作流内多模型交接
> - 用户级库：同一用户跨工作流长期记忆（偏好、铁律、通用结论）

## 何时使用（Trigger）

- 用户说「换模型了 / 接着做 / 继续之前 / 之前做到哪 / 不要从头 / 上下文丢了 / 接手」。
- 用户要求「同一个工作流里两个模型协作 / 让另一个模型立刻搜索之前的记录」。
- **你自己**在一个有交接记录的工作区里开始任何非平凡任务：先 `resume`，再动手。
- 一个多步骤任务进行中：每完成一个实质步骤就用 `note` 落盘；关键决策用 `decide`；收尾写清 `next`。

## 核心原则（铁律）

1. **开工先读**：任何非平凡任务，第一步 `python <skill>/scripts/wf.py resume`。有记录就读，无记录就 `init`。
2. **换模型先读**：察觉到模型切换/新会话，第一件事仍是 `resume`。不要靠猜。
3. **决策必落盘**：定下的方案、排除的方案、用户偏好，用 `decide` 写。避免下一个模型推翻重来。
4. **过程分级记**：普通步骤 `note`；阻塞 `note --kind blocker`；待办 `note --kind todo`；进度 `state --progress`。
5. **收尾必交接**：任务结束/中途停下，用 `state --next "..."` 写清下一步，让接手者零成本续做。
6. **搜索优先**：想知道「之前有没有做过/定过」，先 `search "关键词"`，别重新试错。

## 脚本位置

`scripts/wf.py`（纯 Python 标准库，Python 3 即可）。数据目录默认：`<工作区>/.workbuddy/workflow/`。
可用 `--home DIR` 覆盖；环境变量 `WF_HOME` 同效。模型标注可用 `--model 名` 或 `WF_MODEL`。

## 标准流程

### 1. 开工 / 换模型（必做）

```bash
python <skill>/scripts/wf.py resume
```

输出即完整交接包：目标、状态、参与模型、已确认事实、关键决策、涉及文件、待办、阻塞、下一步提示、最近事件流。读完直接接着做，**不要重新摸索**。

若提示「无活动工作流」：

```bash
python <skill>/scripts/wf.py init "本次任务目标" --model Hy
```

### 2. 工作过程中落盘

```bash
# 完成一个实质步骤
python <skill>/scripts/wf.py note "改完 wf.py 的 resume 输出" --model Hy --files scripts/wf.py

# 定了一条方案决策（会被写进「关键决策」，新模型不会推翻）
python <skill>/scripts/wf.py decide "数据放 .workbuddy/workflow，不放全局，按工作区隔离" --model Hy

# 遇到阻塞
python <skill>/scripts/wf.py note "卡在代理端口" --kind blocker --model Hy

# 更新结构化状态
python <skill>/scripts/wf.py state --progress "3/5" --context "密钥在 secrets/llm_keys.env" --file "src/main.js" --todo "跑端到端测试" --model Hy
```

### 3. 搜索历史

```bash
python <skill>/scripts/wf.py search "端口"            # 全工作流搜
python <skill>/scripts/wf.py search "LiveATC" --wf wf-xxx
```

### 4. 收尾 / 交接

```bash
python <skill>/scripts/wf.py state --next "下一步：跑测试并发布"
python <skill>/scripts/wf.py archive --status "已完成"   # 只在该工作流彻底结束时
```

## 两层记忆库（跨模型 + 跨工作流）

| 层 | 默认路径 | 用途 | 写入方式 |
| --- | --- | --- | --- |
| 工作区库 | `<工作区>/.workbuddy/workflow/` | 同一工作流内多模型交接（默认） | `init "目标"` |
| 用户级库 | `~/.workbuddy/workflow-user/` | 同一用户跨工作流长期记忆 | `init "目标" --scope user` |

- `resume` / `search` / `list` **默认合并两层**：resume 会列出「其他工作流记忆 · 跨工作流可接续」，直接看到别的工作流下一步，用 `resume --wf <id>` 读取。
- 用户级库适合放：通用偏好、铁律、踩过的坑、跨项目结论。例：`init "用户偏好：网页不用外部 CDN" --scope user`，再 `decide "全部内联"`。
- 写用户级工作流时给命令加 `--scope user`（如 `python wf.py --scope user decide "结论"`）；该库只有一条工作流时会自动选中。
- `switch <id>` 跨库切换且互斥；`WF_USER_HOME` 可改用户级库路径，`WF_HOME` 可改工作区库路径。
- `--home DIR` 是隔离沙箱：指定后只查该目录，不合并两层（用于测试）。

## 多模型协作约定

- 每个模型每次落盘都带 `--model 名字`（如 `Hy` / `GPT` / `Claude`）。resume 会列出「参与模型」，交接包注明哪个模型做了什么。
- 模型切换后，新模型 **不需要**问「之前做了什么」——直接 `resume` + `search` 自行恢复。
- 若当前活动工作流不对，用 `list` 看两层全部、`switch <id>` 切过去。
- 跨**工作区**的历史不在这两层库里：用 `conversation_search` 工具补查（查询要自包含，写清目标与时间范围）。

## 命令速查

| 命令 | 作用 |
| --- | --- |
| `init "目标" [--id slug] [--new]` | 创建/复用工作流 |
| `resume [--wf id] [--last N]` | 打印交接包（核心） |
| `search "关键词" [--wf id]` | 全文搜索记录 |
| `note "文本" [--kind ...] [--detail ..] [--files ..] [--next ..]` | 追加事件 |
| `decide "结论"` | 记关键决策 |
| `state [--goal ..] [--status ..] [--progress ..] [--next ..] [--context ..] [--file ..] [--todo ..] [--done-todo ..] [--blocker ..]` | 更新快照（`|` 分隔多条） |
| `list` / `switch <id>` / `archive` | 管理 |

完整参数说明见 `references/protocol.md`。

## 数据可靠性

- `events.jsonl` 与 `state.json` 为唯一真相源，`LOG.md` / `STATE.md` 只是渲染视图；不要手改渲染文件。
- 日志**追加式**，不会覆盖历史；状态快照每次重写，留当前视角。
- 数据在工作区 `.workbuddy/workflow/`，随项目文件持久化，清理临时文件不会丢（除非用户删 `.workbuddy` 目录本身——提醒不要删）。
