#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wf.py v1.1.0 — 跨模型 / 跨工作流记忆交接台。

两层记忆库：
  工作区库：默认 <workspace>/.workbuddy/workflow/   （同一工作流内多模型交接）
  用户级库：默认 ~/.workbuddy/workflow-user/        （同一用户跨工作流记忆交接）

resume/search/list 默认合并两层；init 默认写工作区库，--scope user 写用户级库。
所有数据不随会话/模型切换丢失。

用法见 SKILL.md 或 `python wf.py help`。
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

NOW_FMT = "%Y-%m-%d %H:%M:%S"


def now() -> str:
    return datetime.now().strftime(NOW_FMT)


def slugify(text: str, maxlen: int = 28) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "-", text.strip(), flags=re.UNICODE)
    s = s.strip("-").lower()
    return (s[:maxlen] or "wf")


def user_home() -> Path:
    return Path(os.environ.get("WF_USER_HOME", Path.home() / ".workbuddy" / "workflow-user")).expanduser()


def workspace_home() -> Path:
    return Path(os.environ.get("WF_HOME", Path.cwd() / ".workbuddy" / "workflow")).expanduser()


def homes_of(args) -> list[Path]:
    """显式 --home 视为隔离沙箱：只用该目录；否则工作区库 + 用户级库。"""
    explicit = getattr(args, "home", None)
    if explicit:
        return [Path(explicit).expanduser()]
    homes = [workspace_home(), user_home()]
    seen = set()
    out = []
    for h in homes:
        key = str(h.resolve())
        if key not in seen:
            seen.add(key)
            out.append(h)
    return out


def home_label(h: Path) -> str:
    return "user" if h.resolve() == user_home().resolve() else "workspace"


def index_path(h: Path) -> Path:
    return h / "INDEX.json"


def load_index(h: Path) -> dict:
    p = index_path(h)
    if not p.exists():
        return {"active": None, "workflows": {}}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"active": None, "workflows": {}}


def save_index(h: Path, idx: dict) -> None:
    h.mkdir(parents=True, exist_ok=True)
    idx["workflows"] = dict(sorted(idx.get("workflows", {}).items()))
    index_path(h).write_text(
        json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = ["# 工作流索引", "", f"**当前活动**：`{idx.get('active') or '（无）'}`", "",
             "| ID | 目标 | 状态 | 更新 |", "| --- | --- | --- | --- |"]
    for wid, meta in idx["workflows"].items():
        lines.append(
            f"| `{wid}` | {meta.get('goal','')} | {meta.get('status','')} | {meta.get('updated','')} |"
        )
    (h / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def wf_dir(h: Path, wid: str) -> Path:
    return h / wid


def state_path(h: Path, wid: str) -> Path:
    return wf_dir(h, wid) / "state.json"


def events_path(h: Path, wid: str) -> Path:
    return wf_dir(h, wid) / "events.jsonl"


def load_state(h: Path, wid: str) -> dict:
    p = state_path(h, wid)
    if not p.exists():
        raise SystemExit(f"[错误] 工作流 `{wid}` 不存在（{home_label(h)} 库）。先 init 或 list。")
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(h: Path, wid: str, st: dict) -> None:
    d = wf_dir(h, wid)
    d.mkdir(parents=True, exist_ok=True)
    st["updated"] = now()
    st["scope"] = home_label(h)
    state_path(h, wid).write_text(
        json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    render_state_md(h, wid, st)
    idx = load_index(h)
    if wid in idx.get("workflows", {}):
        idx["workflows"][wid]["goal"] = st.get("goal", "")
        idx["workflows"][wid]["status"] = st.get("status", "")
        idx["workflows"][wid]["updated"] = st["updated"]
        save_index(h, idx)


def render_state_md(h: Path, wid: str, st: dict) -> None:
    def bullets(items):
        return "\n".join(f"- {x}" for x in items) if items else "- （空）"

    numbered = (
        "\n".join(f"{i+1}. {x}" for i, x in enumerate(st.get("todos", [])))
        if st.get("todos") else "- （空）"
    )
    md = f"""# 工作流状态快照 · {wid}（{home_label(h)} 库）

- 目标：{st.get('goal','')}
- 状态：{st.get('status','')}
- 进度：{st.get('progress','') or '（未设）'}
- 创建：{st.get('created','')}
- 更新：{st.get('updated','')}
- 参与模型：{', '.join(st.get('models', [])) or '（未标注）'}

## 已确认事实 / 上下文
{bullets(st.get('context', []))}

## 关键决策（勿重复推翻）
{bullets(st.get('decisions', []))}

## 涉及文件 / 路径
{bullets(st.get('files', []))}

## 待办 / 下一步
{numbered}

## 阻塞 / 风险
{bullets(st.get('blockers', []))}

## 下一步交接提示
{st.get('next','（无）')}

> 详细过程见 LOG.md（追加式，按时间）。换模型/换工作流后先运行 `python wf.py resume`。
"""
    (wf_dir(h, wid) / "STATE.md").write_text(md, encoding="utf-8")


def append_event(h: Path, wid: str, ev: dict) -> None:
    d = wf_dir(h, wid)
    d.mkdir(parents=True, exist_ok=True)
    with events_path(h, wid).open("a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    tag = f"[{ev.get('model','')}] " if ev.get("model") else ""
    with (d / "LOG.md").open("a", encoding="utf-8") as f:
        f.write(f"## {ev['ts']} · {ev.get('kind','note')} · {tag}{ev.get('text','')}\n")
        if ev.get("detail"):
            f.write(f"\n{ev['detail']}\n")
        if ev.get("tags"):
            f.write(f"\n标签：{', '.join(ev['tags'])}\n")
        if ev.get("files"):
            f.write(f"\n文件：{', '.join(ev['files'])}\n")
        f.write("\n")


def resolve(args) -> tuple[Path, str]:
    """定位活动工作流；--scope 限定库，--wf 可按 id 跨库找。"""
    homes = homes_of(args)
    scope = getattr(args, "scope", None)
    if scope == "user":
        homes = [user_home()]
    elif scope == "workspace":
        homes = [workspace_home()]
    if getattr(args, "wf", None):
        key = slugify(args.wf)
        for h in homes:
            for wid in load_index(h).get("workflows", {}):
                if slugify(wid) == key or wid == args.wf:
                    return h, wid
        raise SystemExit(f"[错误] 找不到工作流 `{args.wf}`。用 list 查看。")
    for h in homes:
        idx = load_index(h)
        if idx.get("active") and idx["active"] in idx.get("workflows", {}):
            return h, idx["active"]
        # 指定 scope 且该库无活动时，库内仅一个工作流则自动选中
        if scope and len(idx.get("workflows", {})) == 1:
            return h, next(iter(idx["workflows"]))
    raise SystemExit("[错误] 无活动工作流。先 `init \"目标\"` 创建。")


def pick_model(args) -> str:
    return getattr(args, "model", None) or os.environ.get("WF_MODEL", "")


def cmd_init(args):
    goal = args.goal.strip()
    if not goal:
        raise SystemExit("[错误] init 需要目标描述。")
    h = user_home() if getattr(args, "scope", None) == "user" else homes_of(args)[0]
    idx = load_index(h)
    if idx.get("active") and not args.new:
        wid = idx["active"]
        st = load_state(h, wid)
        st["goal"] = goal
        save_state(h, wid, st)
        print(f"[复用活动工作流] {wid}（{home_label(h)} 库）")
        print(f"目标已更新为：{goal}")
        return
    wid = slugify(args.id or goal)
    if wid in idx.get("workflows", {}):
        wid = f"{wid}-{datetime.now().strftime('%H%M%S')}"
    st = {
        "id": wid, "goal": goal, "status": args.status or "进行中", "progress": "",
        "created": now(), "updated": now(), "scope": home_label(h),
        "models": [pick_model(args)] if pick_model(args) else [],
        "context": [], "decisions": [], "files": [], "todos": [], "blockers": [], "next": "",
    }
    save_state(h, wid, st)
    idx.setdefault("workflows", {})[wid] = {
        "goal": goal, "status": st["status"], "created": st["created"], "updated": st["updated"]
    }
    idx["active"] = wid
    save_index(h, idx)
    append_event(h, wid, {
        "ts": now(), "kind": "init", "model": pick_model(args),
        "text": f"工作流启动：{goal}", "detail": "", "tags": [], "files": []
    })
    print(f"[已创建] {wid}（{home_label(h)} 库）")
    print(f"数据目录：{wf_dir(h, wid)}")
    print("开工已记录。后续每完成一步用 `note`，关键结论用 `decide`。")


def cmd_note(args):
    h, wid = resolve(args)
    model = pick_model(args)
    ev = {
        "ts": now(), "kind": args.kind, "model": model,
        "text": args.text, "detail": args.detail or "",
        "tags": [t.strip() for t in (args.tags or "").split(",") if t.strip()],
        "files": [f.strip() for f in (args.files or "").split(",") if f.strip()],
    }
    append_event(h, wid, ev)
    st = load_state(h, wid)
    if model and model not in st["models"]:
        st["models"].append(model)
    for f in ev["files"]:
        if f not in st["files"]:
            st["files"].append(f)
    if args.kind == "decision" and args.text not in st["decisions"]:
        st["decisions"].append(args.text)
    if args.kind == "blocker" and args.text not in st["blockers"]:
        st["blockers"].append(args.text)
    if args.kind == "todo" and args.text not in st["todos"]:
        st["todos"].append(args.text)
    if args.next:
        st["next"] = args.next
    save_state(h, wid, st)
    print(f"[已记录 {args.kind}] {wid} · {args.text}")


def cmd_decide(args):
    args.kind = "decision"
    cmd_note(args)


def cmd_state(args):
    h, wid = resolve(args)
    st = load_state(h, wid)
    for key in ("goal", "status", "progress", "next"):
        val = getattr(args, key, None)
        if val is not None:
            st[key] = val
    for attr, key in (("context", "context"), ("decision", "decisions"), ("file", "files"),
                      ("todo", "todos"), ("blocker", "blockers"), ("done_todo", "todos")):
        raw = getattr(args, attr, None)
        if not raw:
            continue
        for x in raw.split("|"):
            x = x.strip()
            if not x:
                continue
            if attr == "done_todo":
                if x in st[key]:
                    st[key].remove(x)
            elif x not in st[key]:
                st[key].append(x)
    if args.clear_blockers:
        st["blockers"] = []
    model = pick_model(args)
    if model and model not in st["models"]:
        st["models"].append(model)
    save_state(h, wid, st)
    print(f"[状态已更新] {wid}（{home_label(h)} 库）")


def cmd_switch(args):
    target = args.switch_id
    homes = homes_of(args)
    found = None
    for h in homes:
        idx = load_index(h)
        for wid in idx.get("workflows", {}):
            if slugify(wid) == slugify(target) or wid == target:
                found = (h, wid)
                break
        if found:
            break
    if not found:
        raise SystemExit(f"[错误] 找不到工作流 `{target}`。用 list 查看。")
    h, wid = found
    for oh in homes:
        idx = load_index(oh)
        want = wid if oh.resolve() == h.resolve() else None
        if idx.get("active") != want:
            idx["active"] = want
            save_index(oh, idx)
    print(f"[已切换] 当前工作流：{wid}（{home_label(h)} 库，跨库互斥）")


def cmd_list(args):
    homes = homes_of(args)
    any_wf = False
    for h in homes:
        idx = load_index(h)
        label = home_label(h)
        print(f"\n=== {label} 库：{h} ===")
        print(f"当前活动：{idx.get('active') or '（无）'}")
        if not idx.get("workflows"):
            print("（空）")
            continue
        any_wf = True
        for wid, m in idx["workflows"].items():
            mark = " *" if wid == idx.get("active") else ""
            print(f"- {wid}{mark}  [{m.get('status','')}]  {m.get('goal','')}  (更新 {m.get('updated','')})")
    if not any_wf:
        print("\n尚无工作流。运行 `init \"目标\"` 创建。")


def load_events(h: Path, wid: str) -> list:
    p = events_path(h, wid)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def format_event(ev: dict) -> str:
    tag = f"[{ev.get('model','')}]" if ev.get("model") else "[未标注]"
    base = f"- {ev.get('ts','')} {tag} {ev.get('kind','')}：{ev.get('text','')}"
    if ev.get("detail"):
        base += f"\n    {ev['detail']}"
    if ev.get("tags"):
        base += f"\n    标签：{', '.join(ev['tags'])}"
    if ev.get("files"):
        base += f"\n    文件：{', '.join(ev['files'])}"
    return base


def cmd_resume(args):
    h, wid = resolve(args)
    st = load_state(h, wid)
    evs = load_events(h, wid)
    print("=" * 64)
    print(f"工作流交接包 · {wid} · {home_label(h)} 库")
    print("=" * 64)
    print(f"目标：{st.get('goal','')}")
    print(f"状态：{st.get('status','')}｜进度：{st.get('progress','') or '未设'}")
    print(f"参与模型：{', '.join(st.get('models', [])) or '未标注'}")
    print(f"创建：{st.get('created','')}｜更新：{st.get('updated','')}")
    print("\n【已确认事实】")
    print("\n".join(f"  - {x}" for x in st.get("context", [])) or "  - （空）")
    print("\n【关键决策 · 勿重复推翻】")
    print("\n".join(f"  - {x}" for x in st.get("decisions", [])) or "  - （空）")
    print("\n【涉及文件】")
    print("\n".join(f"  - {x}" for x in st.get("files", [])) or "  - （空）")
    print("\n【待办】")
    print("\n".join(f"  {i+1}. {x}" for i, x in enumerate(st.get("todos", []))) or "  - （空）")
    print("\n【阻塞】")
    print("\n".join(f"  - {x}" for x in st.get("blockers", [])) or "  - （空）")
    print(f"\n【下一步交接提示】\n  {st.get('next','（无）')}")

    # 跨工作流记忆：另一层库的所有工作流摘要
    others = []
    for oh in homes_of(args):
        for oid, meta in load_index(oh).get("workflows", {}).items():
            if oh.resolve() == h.resolve() and oid == wid:
                continue
            ost = load_state(oh, oid)
            others.append((home_label(oh), oid, meta, ost.get("next", "")))
    print(f"\n【其他工作流记忆 · 跨工作流可接续（{len(others)}）】")
    if others:
        for label, oid, meta, onext in others:
            print(f"  - [{label}] {oid}｜{meta.get('status','')}｜{meta.get('goal','')}")
            print(f"      下一步：{onext or '（无）'}  → 用 `resume --wf {oid}` 读取")
    else:
        print("  - （无其他工作流）")

    print(f"\n【过程记录 · 最近 {args.last} 条 / 共 {len(evs)} 条】")
    for ev in evs[-args.last:]:
        print("  " + format_event(ev).replace("\n", "\n  "))
    print("=" * 64)
    print("读完即可接着做；不要重新摸索。完成后用 `note` 记一步。")


def cmd_search(args):
    kw = args.query.lower()
    homes = homes_of(args)
    if args.wf:
        homes = [h for h in homes if args.wf in load_index(h).get("workflows", {})]
    hits = 0
    for h in homes:
        for wid in load_index(h).get("workflows", {}):
            label = home_label(h)
            st = load_state(h, wid)
            if any(kw in str(v).lower() for k, v in st.items() if isinstance(v, (str, list))):
                hits += 1
                print(f"\n### 状态命中 · [{label}] {wid}")
                print(f"  目标：{st.get('goal','')}")
                print(f"  下一步：{st.get('next','')}")
            for ev in load_events(h, wid):
                if kw in json.dumps(ev, ensure_ascii=False).lower():
                    hits += 1
                    print(f"\n### 事件命中 · [{label}] {wid}")
                    print("  " + format_event(ev).replace("\n", "\n  "))
    print(f"\n共 {hits} 处命中（已搜 {len(homes)} 层记忆库）。")


def cmd_archive(args):
    h, wid = resolve(args)
    st = load_state(h, wid)
    st["status"] = args.status or "已完成"
    st["next"] = st.get("next") or "（已归档）"
    save_state(h, wid, st)
    append_event(h, wid, {
        "ts": now(), "kind": "archive", "model": pick_model(args),
        "text": f"工作流归档：{st['status']}", "detail": "", "tags": [], "files": []
    })
    idx = load_index(h)
    if idx.get("active") == wid:
        idx["active"] = None
    save_index(h, idx)
    print(f"[已归档] {wid} · {st['status']}")


HELP = """wf.py v1.1.0 — 跨模型 / 跨工作流记忆交接台

两层记忆库：
  工作区库  <workspace>/.workbuddy/workflow/   同一工作流多模型交接（默认 init 落这里）
  用户级库  ~/.workbuddy/workflow-user/        同一用户跨工作流记忆（--scope user）
resume/search/list 默认合并两层；显式 --home 时只查该目录。

核心命令：
  init "目标" [--id slug] [--new] [--scope user]   创建/复用工作流
  resume [--wf id] [--last N]       打印交接包 + 其他工作流记忆（换模型/换工作流第一件事）
  search "关键词" [--wf id]         跨两层全库搜索
  note "做了什么" [--kind note|decision|blocker|todo|progress]
        [--detail 说明] [--tags a,b] [--files p1,p2] [--next "下一步"] [--model 名]
  decide "结论"                     = note --kind decision（决策写这里，避免被推翻）
  state [--goal ..] [--status ..] [--progress ..] [--next ..]
        [--context a|b] [--decision a|b] [--file a|b] [--todo a|b]
        [--done-todo a|b] [--blocker a|b] [--clear-blockers]
  list                              列出两层所有工作流
  switch <id>                       跨库切换活动工作流（互斥）
  archive [--status 文本]           归档当前工作流

通用参数：
  --home DIR    隔离沙箱目录（指定后不合并用户级库；也支持 WF_HOME）
  --wf ID       指定工作流（默认当前活动）
  --model NAME  标注哪个模型做的（也可用 WF_MODEL）
  --scope user  init 专用：写到用户级跨工作流记忆库

用户级库可用 WF_USER_HOME 覆盖，默认 ~/.workbuddy/workflow-user/。
"""


def build_parser():
    p = argparse.ArgumentParser(description="跨模型/跨工作流记忆交接台", add_help=False)
    p.add_argument("--home", default=None)
    p.add_argument("--wf", default=None)
    p.add_argument("--model", default=None)
    p.add_argument("--scope", default=None)
    sub = p.add_subparsers(dest="cmd")

    sp = sub.add_parser("init")
    sp.add_argument("goal")
    sp.add_argument("--id", default=None)
    sp.add_argument("--new", action="store_true")
    sp.add_argument("--status", default=None)

    sp = sub.add_parser("resume")
    sp.add_argument("--last", type=int, default=20)

    sp = sub.add_parser("search")
    sp.add_argument("query")

    sp = sub.add_parser("note")
    sp.add_argument("text")
    sp.add_argument("--kind", default="note",
                    choices=["note", "decision", "blocker", "todo", "progress", "archive"])
    sp.add_argument("--detail", default=None)
    sp.add_argument("--tags", default=None)
    sp.add_argument("--files", default=None)
    sp.add_argument("--next", default=None)

    sp = sub.add_parser("decide")
    sp.add_argument("text")
    sp.add_argument("--detail", default=None)
    sp.add_argument("--tags", default=None)
    sp.add_argument("--files", default=None)
    sp.add_argument("--next", default=None)

    sp = sub.add_parser("state")
    for k in ("goal", "status", "progress", "next", "context", "decision",
              "file", "todo", "blocker"):
        sp.add_argument("--" + k, default=None)
    sp.add_argument("--done-todo", default=None)
    sp.add_argument("--clear-blockers", action="store_true")

    sub.add_parser("list")
    sp = sub.add_parser("switch")
    sp.add_argument("switch_id")
    sp = sub.add_parser("archive")
    sp.add_argument("--status", default=None)
    sub.add_parser("help")

    for sp in sub.choices.values():
        for k in ("home", "wf", "model", "scope"):
            sp.add_argument("--" + k, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    return p


def main():
    args = build_parser().parse_args()
    if args.cmd in (None, "help"):
        print(HELP)
        return
    fn = {
        "init": cmd_init, "resume": cmd_resume, "search": cmd_search,
        "note": cmd_note, "decide": cmd_decide, "state": cmd_state,
        "list": cmd_list, "switch": cmd_switch, "archive": cmd_archive,
    }[args.cmd]
    fn(args)


if __name__ == "__main__":
    main()
