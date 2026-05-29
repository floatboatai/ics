#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_examples.py — 生成并校验 ICS Automation Template Spec 的示例文件。

产出(写入 ../examples/,CRLF 行尾,RFC 5545 §3.1 折行,UTF-8 安全):
  after.ics        v0.1 模板 DRY 等价重写(修复版:emoji/标点/折行)
  multi-stage.ics  v0.2 多阶段 VALARM + 输出渠道 + 执行模式 + RECUR-TYPE

不改写 before.ics(它是"原始 Floatboat 导出"的忠实快照,保持未折行)。

回归校验:解析 after.ics,按模板展开每个事件的 OBJECTIVE-REF,
必须与 before.ics 中对应事件的 AUTOMATION-OBJECTIVE 逐字相等。
这是 SPEC §12 / 附录C 要求的等价性回归测试。

无第三方依赖。运行:  python tools/build_examples.py
"""
from __future__ import annotations
import os
import re
import sys

CRLF = "\r\n"
HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.normpath(os.path.join(HERE, "..", "examples"))

# 赛前播报模板(全角标点,无需 iCal 转义;占位符 snake_case)
MATCH_PREVIEW = (
    "深度搜索本场比赛（{{home}} vs {{away}}）赛前播报。请从网络抓取这两支"
    "球队近期的首发阵容、伤病情况、历史交锋记录和专家预测，并排版生成一份"
    "专属、高表现力的精美 HTML 报告，作为赛前全方位指南提供给用户。"
)

# FIFA 两场事件:变量值含国旗 emoji —— 修复 v0.1 的 emoji 丢失问题
FIFA_EVENTS = [
    {
        "uid": "floatboat_calendar:niaUqsbie5QX7f3PTt@floatboat.local",
        "dtstart": "20260611T120000Z", "dtend": "20260611T140000Z",
        "summary": "⚽️ Mexico 🇲🇽 vs South Africa 🇿🇦 | Group A",
        "description": ("🏆 FIFA World Cup 2026\\n\\n🏟 Venue: Estadio Azteca, "
                        "Mexico City, Mexico\\n📅 Stage: Group A\\n🔥 Note: 🌟 "
                        "Opening Match!\\n\\n由 Floatboat.ai 自动化生成与同步\\n"
                        "用 AI 把日历提醒变成可执行任务：https://floatboat.ai"),
        "location": "Estadio Azteca, Mexico City, Mexico",
        "event_id": "floatboat_calendar:niaUqsbie5QX7f3PTt",
        "binding_id": "niaUqsbie5QX7f3PTt",
        "task_id": "automation-task-D7JQ3Xxz",
        "ref": "home=Mexico 🇲🇽,away=South Africa 🇿🇦",
    },
    {
        "uid": "floatboat_calendar:VQEfEQERDXZmEBm1hY@floatboat.local",
        "dtstart": "20260611T160000Z", "dtend": "20260611T180000Z",
        "summary": "⚽️ Korea Republic 🇰🇷 vs Czechia 🇨🇿 | Group A",
        "description": ("🏆 FIFA World Cup 2026\\n\\n🏟 Venue: Estadio Guadalajara, "
                        "Guadalajara, Mexico\\n📅 Stage: Group A\\n由 Floatboat.ai "
                        "自动化生成与同步\\n用 AI 把日历提醒变成可执行任务："
                        "https://floatboat.ai"),
        "location": "Estadio Guadalajara, Guadalajara, Mexico",
        "event_id": "floatboat_calendar:VQEfEQERDXZmEBm1hY",
        "binding_id": "VQEfEQERDXZmEBm1hY",
        "task_id": "automation-task-b2I8QAoT",
        "ref": "home=Korea Republic 🇰🇷,away=Czechia 🇨🇿",
    },
]


def fold(line: str, limit: int = 75) -> str:
    """按 RFC 5545 §3.1 折行:每物理行 ≤ limit 字节,在码点边界折,
    续行以单个空格开头(解包时移除)。续行数据预算 = limit-1(让出前导空格)。"""
    pieces, cur, n, budget = [], [], 0, limit
    for ch in line:
        b = len(ch.encode("utf-8"))
        if n + b > budget:
            pieces.append("".join(cur))
            cur, n, budget = [ch], b, limit - 1
        else:
            cur.append(ch)
            n += b
    pieces.append("".join(cur))
    return (CRLF + " ").join(pieces)


def emit(lines: list[str], props: list[tuple[str, str]]) -> None:
    for name, val in props:
        lines.append(fold(f"{name}:{val}"))


def build_after() -> str:
    L = ["BEGIN:VCALENDAR"]
    emit(L, [
        ("VERSION", "2.0"),
        ("PRODID", "-//Floatboat//Automation Calendar//EN"),
        ("CALSCALE", "GREGORIAN"),
        ("X-FLOATBOAT-EXPORT-SCHEMA", "calendar-event-extension"),
        ("X-FLOATBOAT-PROFILE-VERSION", "2"),
        ("X-FLOATBOAT-PROMPT-TEMPLATE;ID=match-preview;VERSION=1;LANG=zh-CN",
         MATCH_PREVIEW),
    ])
    for ev in FIFA_EVENTS:
        L.append("BEGIN:VEVENT")
        emit(L, [
            ("UID", ev["uid"]),
            ("DTSTAMP", "20260525T054011Z"),
            ("DTSTART", ev["dtstart"]),
            ("DTEND", ev["dtend"]),
            ("SUMMARY", ev["summary"]),
            ("DESCRIPTION", ev["description"]),
            ("LOCATION", ev["location"]),
            ("X-FLOATBOAT-PROVIDER-KIND", "floatboat_calendar"),
            ("X-FLOATBOAT-EVENT-ID", ev["event_id"]),
            ("X-FLOATBOAT-BINDING-ID", ev["binding_id"]),
            ("X-FLOATBOAT-TASK-ID", ev["task_id"]),
            ("X-FLOATBOAT-EXECUTION-MODE", "READONLY"),
            ("X-FLOATBOAT-AUTOMATION-STATUS", "active"),
            ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=match-preview;VERSION=1",
             ev["ref"]),
            ("X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR", "start"),
            ("X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS", "-7200"),
        ])
        L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


# ---- multi-stage.ics:产品发布 T-14 → T+1,演示 v0.2 阶段/渠道/模式/递归 ----
MS_TEMPLATES = [
    ("launch-checklist",
     "为「{{product}}」发布生成上线前检查清单：覆盖灰度开关、回滚预案、监控看板"
     "与负责人签收，逐项列出并标注 owner。"),
    ("launch-teaser",
     "为「{{product}}」撰写一条面向社媒的预热推文初稿：突出核心卖点与发布时间，"
     "控制在 140 字内，并附 3 个备选标题。"),
    ("launch-report",
     "拉取「{{product}}」发布后 24 小时的关键指标（错误率、延迟、转化、活跃），"
     "与上一版本基线对比，生成一页式复盘报告。"),
]

# 每个阶段 = 一个 VALARM。trigger 为 ISO 8601 duration(负=T-N,正=T+N)。
MS_STAGES = [
    {"stage": "t-14", "trigger": "-P14D", "desc": "T-14 生成上线前检查清单",
     "action": "checklist", "mode": "ASSIST", "channel": "NOTION",
     "ref": ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=launch-checklist;VERSION=1",
             "product=Floatboat 2.0")},
    {"stage": "t-7", "trigger": "-P7D", "desc": "T-7 生成社媒预热推文初稿",
     "action": "draft_content", "mode": "ASSIST", "channel": "FEISHU",
     "ref": ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=launch-teaser;VERSION=1",
             "product=Floatboat 2.0")},
    {"stage": "t-3", "trigger": "-P3D", "desc": "T-3 预发布环境全链路冒烟测试",
     "action": "report", "mode": "READONLY", "channel": "WEBHOOK",
     "ref": ("X-FLOATBOAT-OBJECTIVE",
             "对「Floatboat 2.0」预发布环境执行全链路冒烟测试，汇总通过/失败用例"
             "并标红阻断项。")},
    {"stage": "t-0", "trigger": "PT0S", "desc": "发布日 上线最终确认",
     "action": "reminder", "mode": "READONLY", "channel": "FEISHU",
     "ref": ("X-FLOATBOAT-OBJECTIVE",
             "发布日：推送上线检查清单的最终确认与值班联系人，确保各 owner 就位。")},
    {"stage": "t+1", "trigger": "P1D", "desc": "T+1 发布后 24h 指标复盘",
     "action": "report", "mode": "READONLY", "channel": "FEISHU",
     "ref": ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=launch-report;VERSION=1",
             "product=Floatboat 2.0")},
]


def build_multistage() -> str:
    L = ["BEGIN:VCALENDAR"]
    head = [
        ("VERSION", "2.0"),
        ("PRODID", "-//Floatboat//Automation Calendar//EN"),
        ("CALSCALE", "GREGORIAN"),
        ("X-FLOATBOAT-EXPORT-SCHEMA", "calendar-event-extension"),
        ("X-FLOATBOAT-PROFILE-VERSION", "2"),
    ]
    for tid, body in MS_TEMPLATES:
        head.append(
            (f"X-FLOATBOAT-PROMPT-TEMPLATE;ID={tid};VERSION=1;LANG=zh-CN", body))
    emit(L, head)

    L.append("BEGIN:VEVENT")
    emit(L, [
        ("UID", "launch-floatboat-2-0@floatboat.local"),
        ("DTSTAMP", "20260525T054011Z"),
        ("DTSTART", "20260618T020000Z"),
        ("DTEND", "20260618T030000Z"),
        ("SUMMARY", "🚀 Floatboat 2.0 发布"),
        ("DESCRIPTION",
         "由 Floatboat.ai 自动化生成与同步\\n多阶段发布流程："
         "T-14 检查清单 → T-7 预热 → T-3 冒烟 → 发布日 → T+1 复盘"),
        ("X-FLOATBOAT-PROVIDER-KIND", "floatboat_calendar"),
        ("X-FLOATBOAT-EVENT-ID", "floatboat_calendar:launch-floatboat-2-0"),
        ("X-FLOATBOAT-TASK-ID", "automation-task-launch200"),
        ("X-FLOATBOAT-AUTOMATION-STATUS", "active"),
        ("X-FLOATBOAT-EXECUTION-MODE", "ASSIST"),
        ("X-FLOATBOAT-URGENCY", "soft"),
        ("X-FLOATBOAT-INPUT-SOURCE", "API"),
        ("X-FLOATBOAT-INPUT-URI", "api://github/{{REPO}}"),
        ("X-FLOATBOAT-OUTPUT-CHANNEL", "FEISHU"),
        ("X-FLOATBOAT-OUTPUT-TARGET", "feishu://chat/{{CHAT_ID}}"),
        ("X-FLOATBOAT-ALERT-CHANNEL", "BARK"),
        # 结构化值里的 ; 按 §8.1 转义为 \;(引擎读取时解包)
        ("X-FLOATBOAT-RETRY-POLICY", "MAX=3\\;INTERVAL=5m\\;BACKOFF=exponential"),
        ("X-FLOATBOAT-TIMEOUT", "PT15M"),
        ("X-FLOATBOAT-DRY-RUN", "FALSE"),
        ("X-FLOATBOAT-RECUR-TYPE", "ONCE"),
    ])
    for s in MS_STAGES:
        L.append("BEGIN:VALARM")
        emit(L, [
            ("UID", f"stage-{s['stage']}@floatboat.local"),
            ("ACTION", "DISPLAY"),
            (f"TRIGGER;RELATED=START", s["trigger"]),
            ("DESCRIPTION", s["desc"]),
            ("X-FLOATBOAT-STAGE-ID", s["stage"]),
            ("X-FLOATBOAT-STAGE-ACTION", s["action"]),
            s["ref"],
            ("X-FLOATBOAT-OUTPUT-CHANNEL", s["channel"]),
            ("X-FLOATBOAT-EXECUTION-MODE", s["mode"]),
        ])
        L.append("END:VALARM")
    L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


# --------------------------- 解包 / 解析 / 展开 ---------------------------
def unfold(raw: str) -> list[str]:
    raw = raw.replace(CRLF, "\n").replace("\r", "\n")
    raw = re.sub(r"\n[ \t]", "", raw)        # 去掉续行
    return [ln for ln in raw.split("\n") if ln != ""]


def vevents(lines: list[str]) -> list[list[str]]:
    """切出顶层 VEVENT 的属性行(跳过 VALARM 内部)。"""
    blocks, cur, depth_alarm = [], None, False
    for ln in lines:
        if ln == "BEGIN:VEVENT":
            cur = []
        elif ln == "END:VEVENT":
            blocks.append(cur)
            cur = None
        elif ln == "BEGIN:VALARM":
            depth_alarm = True
        elif ln == "END:VALARM":
            depth_alarm = False
        elif cur is not None and not depth_alarm:
            cur.append(ln)
    return blocks


def prop(block: list[str], name: str):
    for ln in block:
        head, _, val = ln.partition(":")
        if head.split(";")[0] == name:
            return head, val
    return None, None


def expand(template: str, ref_value: str) -> str:
    out = template
    for pair in ref_value.split(","):
        k, _, v = pair.partition("=")
        out = out.replace("{{" + k.strip() + "}}", v)
    return out


def verify() -> bool:
    with open(os.path.join(EXAMPLES, "before.ics"), encoding="utf-8") as f:
        before = vevents(unfold(f.read()))
    with open(os.path.join(EXAMPLES, "after.ics"), encoding="utf-8") as f:
        after_lines = unfold(f.read())
    after = vevents(after_lines)

    templates = {}
    for ln in after_lines:
        head, _, val = ln.partition(":")
        if head.split(";")[0] == "X-FLOATBOAT-PROMPT-TEMPLATE":
            tid = next(p.split("=", 1)[1] for p in head.split(";")
                       if p.startswith("ID="))
            templates[tid] = val

    want = {prop(b, "UID")[1]: prop(b, "X-FLOATBOAT-AUTOMATION-OBJECTIVE")[1]
            for b in before}

    ok = True
    for b in after:
        uid = prop(b, "UID")[1]
        head, ref_val = prop(b, "X-FLOATBOAT-OBJECTIVE-REF")
        tid = next(p.split("=", 1)[1] for p in head.split(";")
                   if p.startswith("TEMPLATE="))
        got = expand(templates[tid], ref_val)
        exp = want.get(uid)
        status = "PASS" if got == exp else "FAIL"
        if got != exp:
            ok = False
        print(f"  [{status}] {uid}")
        if got != exp:
            print(f"    expected: {exp}")
            print(f"    got     : {got}")
    return ok


def main() -> int:
    os.makedirs(EXAMPLES, exist_ok=True)
    for fname, builder in (("after.ics", build_after),
                           ("multi-stage.ics", build_multistage)):
        path = os.path.join(EXAMPLES, fname)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(builder())
        print(f"wrote {path}")
    # 折行硬约束:任何物理行的 UTF-8 字节数 ≤ 75
    for fname in ("before.ics", "after.ics", "multi-stage.ics"):
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f.read().split("\n"), 1):
                line = line.rstrip("\r")
                if len(line.encode("utf-8")) > 75 and fname != "before.ics":
                    print(f"  [WARN] {fname}:{i} 物理行 > 75 字节")
    print("\n等价性校验 (after.ics 展开 == before.ics OBJECTIVE):")
    ok = verify()
    print("\n结果:", "✅ 全部等价" if ok else "❌ 存在不等价")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
