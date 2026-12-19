// DSH plugin entry — workflow-handoff
// 本体是 Agent Skill（SKILL.md + scripts/wf.py），此模块只做插件加载标记，
// 不注册任何工具、不联网、不写文件，保证最小副作用面。
export const name = 'dsh-workflow-handoff'

export function apply(ctx) {
  // 纯 skill 包：真正的逻辑由 agent 加载 SKILL.md 后调用 scripts/wf.py 完成。
  // 这里只保留一个可观测的加载标记，方便在 DSH 日志里确认插件已加载。
  ctx?.logger?.info?.('[dsh-workflow-handoff] skill loaded (v1.1.0)')
}
