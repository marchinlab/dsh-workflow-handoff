# dsh-workflow-handoff

> 换模型、换会话、换工作流，下一个 AI 不再从零摸索。

本项目授权 [DSH Plugin](https://dsh-plugin.org/) 收录本仓库，并在该站展示插件信息。

一个 [Agent Skill](https://agentskills.io) 规范的工作流交接插件，给 DeepSeek Harness（DSH）、Claude Code、Codex、WorkBuddy 等兼容 agent 用。把工作流状态写成**工作区文件**，不随会话/模型切换丢失。换模型后新模型一条命令读回完整交接包，直接续做。

## 一句话价值

安装后，同一工作流中途换模型、或同一用户跨工作流接手时，AI 会先读回前序流程、关键决策、改过哪些文件、待办和下一步，不再从头摸索。

## 解决什么

- 工作做到一半换模型，新模型忘了前序流程、关键决策、改过哪些文件。
- 同一用户不同工作流之间，重复踩同一个坑、重复定同一条偏好。
- 上下文被压缩/新开会话，之前讨论过什么全靠猜。

## 两层记忆库

| 层 | 默认路径 | 用途 |
| --- | --- | --- |
| 工作区库 | `<工作区>/.workbuddy/workflow/` | 同一工作流内多模型交接 |
| 用户级库 | `~/.workbuddy/workflow-user/` | 同一用户跨工作流长期记忆（偏好/铁律/踩坑） |

`resume` / `search` / `list` 默认合并两层；交接包会列出「其他工作流记忆」及下一步。

## 安装

### DSH 插件中心（源码安装）

```bash
dsh plugin --profile web add github:marchinlab/dsh-workflow-handoff
```

### 作为 Agent Skill 安装（Claude Code / Codex / DSH / WorkBuddy）

```bash
git clone https://github.com/marchinlab/dsh-workflow-handoff.git ~/.agents/skills/workflow-handoff
```

按所用 agent 调整目标目录：

| Agent | 项目级 | 用户级 |
| --- | --- | --- |
| DeepSeek Harness | `<project>/.dsh/skills/` | `~/.dsh/skills/` |
| Claude Code | `<project>/.claude/skills/` | `~/.claude/skills/` |
| Codex | `<project>/.codex/skills/` | `~/.codex/skills/` |
| 其它兼容 agent | 按该 agent 的技能目录约定 | 同上 |

脚本依赖：Python 3（仅标准库）。无需构建、无需 pip/npm 依赖。

## 用法（核心）

```bash
# 开工：创建/复用工作流（记录目标）
python scripts/wf.py init "修 login bug" --model Hy

# 工作过程中：每完成一步、定一条决策就落盘
python scripts/wf.py note "根因是 token 过期" --model Hy
python scripts/wf.py decide "改 refresh 中间件，不改调用方" --model Hy
python scripts/wf.py state --progress "2/4" --next "补单测并跑测试"

# 换模型/换会话接手：第一条命令
python scripts/wf.py resume
# → 打印目标、状态、参与模型、已确认事实、关键决策、涉及文件、待办、阻塞、下一步、最近事件、其他工作流记忆

# 跨工作流长期记忆（用户级）
python scripts/wf.py --scope user init "用户偏好：网页不用外部 CDN"
python scripts/wf.py --scope user decide "全部内联，不用 CDN"

# 回忆
python scripts/wf.py search "token"
python scripts/wf.py list
python scripts/wf.py switch <id>
python scripts/wf.py archive --status "已完成"
```

完整命令见 [`references/protocol.md`](references/protocol.md)；SKILL.md 里写清了「开工/换模型先 resume、决策必落盘、收尾写 next」的铁律，agent 加载后会自动遵守。

## 真实输出示例

`resume` 交接包（节选）：

```
工作流交接包 · 任务a-修-login-bug · workspace 库
目标：任务A：修 login bug
状态：进行中｜进度：未设
参与模型：Hy

【关键决策 · 勿重复推翻】
  - 根因是 token 过期

【下一步交接提示】
  补单测

【其他工作流记忆 · 跨工作流可接续（1）】
  - [user] 用户长期偏好-网页不用-cdn｜进行中｜用户长期偏好：网页不用 CDN
      下一步：推广到其他项目  → 用 `resume --wf 用户长期偏好-网页不用-cdn` 读取
```

## 能力分类

- 一级：记忆与上下文 `memory`
- 二级：上下文管理 / 长期记忆

## 兼容与运行要求

- DSH：>= 0.2.0（skill 目录发现机制）
- Python 3（仅标准库，无第三方依赖）
- 平台：Windows / macOS / Linux
- 形态：Agent Skill 目录 + 最小 DSH 插件入口（`index.js` 导出 `apply(ctx)`）

## 权限与副作用

- 只读写本地文件：`<工作区>/.workbuddy/workflow/` 与 `~/.workbuddy/workflow-user/`。
- 不联网、不调用外部 API、不读取密钥、不注册工具或服务。
- `index.js` 的 `apply(ctx)` 只打一条加载日志，无其他副作用。
- 卸载：删除安装目录即可；工作流数据如需保留，位于上述两个目录，可单独清理。

## 已知限制

- 数据是按工作区/用户级目录持久化，不跨设备同步（如需同步请自行纳入你的同步方案）。
- 默认日志保留最近 20 条展示（`--last N` 可调），完整事件流始终在 `events.jsonl`。

## License

MIT — 见 [LICENSE](LICENSE)。
