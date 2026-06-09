#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_examples.py — 生成并校验 ICS Automation Template Spec 的示例文件。

产出(写入 ../examples/,CRLF 行尾,RFC 5545 §3.1 折行,UTF-8 安全):
  after.ics        v0.1 模板 DRY 等价重写(修复版:emoji/标点/折行)
  public-snapshot.ics
                   v0.12 public-snapshot 导出示例,不携带内部 ID / 运行态
  multi-stage.ics  v0.12 多阶段 VALARM + 阶段依赖 + 输出渠道 + 执行模式
                   + RECUR-TYPE
  threshold-trigger.ics
                   Level 1 非时间阈值触发 + TRIGGER-CONDITION 语法示例
  trend-trigger.ics
                   v0.7 Level 2 条件函数示例
  jscalendar-multi-stage.json
                   v0.12 JSCalendar projection 示例
  schema-alignment.json
                   v0.12 Floatboat 内部 schema / export profile 对齐清单
  conformance-report.json
                   v0.12 正向示例与内置负例的校验报告

不改写 before.ics(它是"原始 Floatboat 导出"的忠实快照,保持未折行)。

回归校验:生成产物必须满足 75 字节折行;multi-stage.ics 的阶段依赖图
必须引用存在且无环,STAGE-ACTION 必须符合 v0.5 注册词表;
threshold-trigger.ics/trend-trigger.ics 的条件表达式必须符合 v0.7 语法;
JSCalendar projection 必须与 multi-stage.ics 的阶段清单一致,且符合与 .ics
相同的导出 profile / 安全占位符边界;schema-alignment.json 必须覆盖 v0.12
内部字段对齐清单;所有生成 .ics 必须符合其声明的 EXPORT-PROFILE;
INPUT-URI/OUTPUT-TARGET 必须符合安全占位符规则;内置负例必须被对应
校验器拒绝;after.ics 展开后必须与 before.ics 中对应事件的
AUTOMATION-OBJECTIVE 逐字相等。

无第三方依赖。运行:  uv run --no-project tools/build_examples.py
"""
from __future__ import annotations
import json
import os
import re
import sys

CRLF = "\r\n"
HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.normpath(os.path.join(HERE, "..", "examples"))
PROFILE_VERSION = "12"
GENERATED_ICS_FILES = (
    "after.ics",
    "public-snapshot.ics",
    "multi-stage.ics",
    "threshold-trigger.ics",
    "trend-trigger.ics",
)
GENERATED_JSCALENDAR_FILES = ("jscalendar-multi-stage.json",)
CONFORMANCE_REPORT = "conformance-report.json"
TOKEN_RE = re.compile(r"^[A-Za-z0-9_.+-]+$")
CORE_STAGE_ACTIONS = {
    "checklist",
    "comparison_table",
    "draft_content",
    "reminder",
    "report",
    "scrape",
    "purchase_order",
}
EXPERIMENTAL_STAGE_ACTION_RE = re.compile(r"^x-[a-z0-9][a-z0-9_-]*$")
COND_TOKEN_RE = re.compile(
    r'\s*(==|!=|>=|<=|>|<|,|\(|\)|"(?:\\.|[^"\\])*"|'
    r'P(?=[A-Z0-9]*\d)(?:\d+Y)?(?:\d+M)?(?:\d+W)?(?:\d+D)?(?:T(?:\d+H)?(?:\d+M)?(?:\d+S)?)?|'
    r'-?\d+(?:\.\d+)?|'
    r'[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)*)'
)
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z][A-Z0-9_]*\}\}")
SECRET_QUERY_RE = re.compile(
    r"(?i)(?:^|[?&;])(access_token|api[_-]?key|auth|bearer|key|password|"
    r"secret|sig|signature|token)="
)
RAW_WEBHOOK_RE = re.compile(r"(?i)^https?://[^/]*(?:hook|webhook|hooks)[^/]*/.+")
JS_RUNTIME_STATE_KEYS = {
    "errorStack",
    "executionHistory",
    "lastRunAt",
    "lastRunError",
    "lastRunStatus",
    "runAttempt",
    "runAttempts",
    "runtimeAttempt",
    "runtimeSessionId",
    "runtimeSessions",
}
JS_SOURCE_OF_TRUTH_KEYS = {
    "actionCapabilities",
    "originSourceEventId",
    "sourceEventId",
    "trustPolicy",
}
SCHEMA_EXPORT_POLICIES = {
    "public-snapshot-allowed",
    "trusted-feed-only",
    "source-of-truth-only",
    "forbidden-runtime-state",
}
SCHEMA_ALIGNMENT_FIELDS: list[dict[str, object]] = [
    {
        "internalName": "ExportProfile",
        "iCalendarProperty": "X-FLOATBOAT-EXPORT-PROFILE",
        "jsCalendarPath": "x-floatboat.exportProfile",
        "exportPolicy": "public-snapshot-allowed",
        "notes": "Declares whether the snapshot was generated as public-snapshot or trusted-extended-feed.",
    },
    {
        "internalName": "CalendarEvent.providerKind",
        "iCalendarProperty": "X-FLOATBOAT-PROVIDER-KIND",
        "jsCalendarPath": "x-floatboat.providerKind",
        "exportPolicy": "public-snapshot-allowed",
        "notes": "Aligns with CalendarProviderKind values such as floatboat_calendar, system_calendar, google_calendar, floatboat_ics_subscription, and external_ics_subscription.",
    },
    {
        "internalName": "CalendarEvent.id",
        "iCalendarProperty": "X-FLOATBOAT-EVENT-ID",
        "jsCalendarPath": "x-floatboat.eventId",
        "exportPolicy": "trusted-feed-only",
        "notes": "Opaque canonical event ID; public user-download snapshots SHOULD omit it and re-bind via UID plus the server source of truth.",
    },
    {
        "internalName": "CalendarEventAutomationProfile.bindingId",
        "iCalendarProperty": "X-FLOATBOAT-BINDING-ID",
        "jsCalendarPath": "x-floatboat.bindingId",
        "exportPolicy": "trusted-feed-only",
        "notes": "Automation binding ID used for trusted Floatboat extended feeds and subscription dedupe.",
    },
    {
        "internalName": "CalendarEventAutomationProfile.taskId",
        "iCalendarProperty": "X-FLOATBOAT-TASK-ID",
        "jsCalendarPath": "x-floatboat.taskId",
        "exportPolicy": "trusted-feed-only",
        "notes": "Stable automation task/template identifier; omitted from generic public snapshots.",
    },
    {
        "internalName": "CalendarEventAutomationProfile.workspaceId",
        "iCalendarProperty": "X-FLOATBOAT-WORKSPACE-ID",
        "jsCalendarPath": "x-floatboat.workspace.id",
        "exportPolicy": "trusted-feed-only",
        "notes": "Workspace identifier; may reveal tenant structure and therefore is not part of public snapshots.",
    },
    {
        "internalName": "CalendarEventAutomationProfile.workspaceName",
        "iCalendarProperty": "X-FLOATBOAT-WORKSPACE-NAME",
        "jsCalendarPath": "x-floatboat.workspace.name",
        "exportPolicy": "trusted-feed-only",
        "notes": "Human-readable workspace label; consumers MAY use it for calendarTitle in trusted feeds.",
    },
    {
        "internalName": "CalendarEventAutomationProfile.status",
        "iCalendarProperty": "X-FLOATBOAT-AUTOMATION-STATUS",
        "jsCalendarPath": "x-floatboat.automationStatus",
        "exportPolicy": "trusted-feed-only",
        "notes": "Canonical values are active, paused, and archived; public snapshots omit it and consumers default to active when absent.",
    },
    {
        "internalName": "CalendarEventAutomationProfile.executionMode",
        "iCalendarProperty": "X-FLOATBOAT-EXECUTION-MODE",
        "jsCalendarPath": "x-floatboat.executionMode",
        "exportPolicy": "trusted-feed-only",
        "notes": "v0.12 canonical tokens are readonly and standard, matching AutomationTaskExecutionMode; legacy READONLY maps to readonly, ASSIST/AUTONOMOUS map to standard.",
    },
    {
        "internalName": "FloatboatTaskBinding.lastRunStatus",
        "legacyIcalendarProperty": "X-FLOATBOAT-LAST-RUN-STATUS",
        "jsCalendarPath": None,
        "exportPolicy": "forbidden-runtime-state",
        "notes": "Runtime state is accepted only for backward-compatible reads; conforming v0.12 producers MUST NOT emit it.",
    },
    {
        "internalName": "AutomationTriggerPolicy",
        "iCalendarProperty": [
            "X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR",
            "X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS",
            "X-FLOATBOAT-AUTOMATION-TRIGGER-AT",
            "VALARM.TRIGGER",
        ],
        "jsCalendarPath": "x-floatboat.triggerPolicy / x-floatboat.stages[].trigger",
        "exportPolicy": "public-snapshot-allowed",
        "notes": "Relative policies align with TRIGGER;RELATED=START|END; absolute policies use X-FLOATBOAT-AUTOMATION-TRIGGER-AT in legacy single-stage form.",
    },
    {
        "internalName": "TaskSpec.objective",
        "iCalendarProperty": [
            "X-FLOATBOAT-OBJECTIVE-REF",
            "X-FLOATBOAT-AUTOMATION-OBJECTIVE",
        ],
        "jsCalendarPath": "x-floatboat.objective / x-floatboat.stages[].objective",
        "exportPolicy": "public-snapshot-allowed",
        "notes": "OBJECTIVE-REF is authoritative when present; AUTOMATION-OBJECTIVE remains a legacy expanded cache.",
    },
    {
        "internalName": "AutomationTaskSourceLink.source",
        "iCalendarProperty": None,
        "jsCalendarPath": None,
        "exportPolicy": "source-of-truth-only",
        "notes": "Source event links are internal binding context; do not mint X-FLOATBOAT-SOURCE-EVENT-ID for public exchange.",
    },
    {
        "internalName": "AutomationTaskSourceLink.originSource",
        "iCalendarProperty": None,
        "jsCalendarPath": None,
        "exportPolicy": "source-of-truth-only",
        "notes": "Origin source links are preserved in the server store for provenance and should not be serialized into .ics.",
    },
    {
        "internalName": "AutomationTaskTrustPolicySummary / actionCapabilities",
        "iCalendarProperty": None,
        "jsCalendarPath": None,
        "exportPolicy": "source-of-truth-only",
        "notes": "Fine-grained autonomy permissions remain in the authoritative task record; executionMode alone never grants capabilities.",
    },
    {
        "internalName": "FloatboatTaskRun / runtimeSessionId / attempt",
        "iCalendarProperty": None,
        "jsCalendarPath": None,
        "exportPolicy": "forbidden-runtime-state",
        "notes": "Run attempts, session IDs, errors, and timestamps are runtime state and MUST NOT be written to .ics or JSCalendar snapshots.",
    },
    {
        "internalName": "FloatboatTaskPrepBundle.sourceEventId",
        "iCalendarProperty": None,
        "jsCalendarPath": None,
        "exportPolicy": "source-of-truth-only",
        "notes": "Preparation bundles are implementation-owned artifacts keyed by sourceEventId inside the server store.",
    },
]
REQUIRED_ALIGNMENT_INTERNALS = {
    "ExportProfile",
    "CalendarEvent.providerKind",
    "CalendarEvent.id",
    "CalendarEventAutomationProfile.bindingId",
    "CalendarEventAutomationProfile.taskId",
    "CalendarEventAutomationProfile.workspaceId",
    "CalendarEventAutomationProfile.workspaceName",
    "CalendarEventAutomationProfile.status",
    "CalendarEventAutomationProfile.executionMode",
    "FloatboatTaskBinding.lastRunStatus",
    "AutomationTriggerPolicy",
    "TaskSpec.objective",
    "AutomationTaskSourceLink.source",
    "AutomationTaskSourceLink.originSource",
    "AutomationTaskTrustPolicySummary / actionCapabilities",
    "FloatboatTaskRun / runtimeSessionId / attempt",
    "FloatboatTaskPrepBundle.sourceEventId",
}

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
        ("X-FLOATBOAT-PROFILE-VERSION", PROFILE_VERSION),
        ("X-FLOATBOAT-EXPORT-PROFILE", "trusted-extended-feed"),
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
            ("X-FLOATBOAT-EXECUTION-MODE", "readonly"),
            ("X-FLOATBOAT-AUTOMATION-STATUS", "active"),
            ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=match-preview;VERSION=1",
             ev["ref"]),
            ("X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR", "start"),
            ("X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS", "-7200"),
        ])
        L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


def build_public_snapshot() -> str:
    L = ["BEGIN:VCALENDAR"]
    emit(L, [
        ("VERSION", "2.0"),
        ("PRODID", "-//Floatboat//Automation Calendar//EN"),
        ("CALSCALE", "GREGORIAN"),
        ("X-FLOATBOAT-EXPORT-SCHEMA", "calendar-event-extension"),
        ("X-FLOATBOAT-PROFILE-VERSION", PROFILE_VERSION),
        ("X-FLOATBOAT-EXPORT-PROFILE", "public-snapshot"),
        ("X-FLOATBOAT-PROMPT-TEMPLATE;ID=meeting-prep;VERSION=1;LANG=zh-CN",
         "为「{{meeting}}」准备会前材料：列出议题、待确认问题、相关链接占位符，"
         "并生成一份可直接发送给参会人的简短摘要。"),
    ])
    L.append("BEGIN:VEVENT")
    emit(L, [
        ("UID", "public-snapshot-meeting-prep@floatboat.local"),
        ("DTSTAMP", "20260608T000000Z"),
        ("DTSTART", "20260615T010000Z"),
        ("DTEND", "20260615T020000Z"),
        ("SUMMARY", "产品评审会前准备"),
        ("DESCRIPTION",
         "由 Floatboat.ai 自动化生成与同步\\n这是 public snapshot 示例："
         "只保留可分享的声明式自动化字段。"),
        ("LOCATION", "线上会议"),
        ("X-FLOATBOAT-PROVIDER-KIND", "floatboat_calendar"),
        ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=meeting-prep;VERSION=1",
         "meeting=产品评审"),
        ("X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR", "start"),
        ("X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS", "-1800"),
        ("X-FLOATBOAT-INPUT-SOURCE", "FILE"),
        ("X-FLOATBOAT-INPUT-URI", "file://{{MEETING_NOTES_ID}}"),
        ("X-FLOATBOAT-OUTPUT-CHANNEL", "FEISHU"),
        ("X-FLOATBOAT-OUTPUT-TARGET", "feishu://chat/{{CHAT_ID}}"),
        ("X-FLOATBOAT-ALERT-CHANNEL", "BARK"),
        ("X-FLOATBOAT-RECUR-TYPE", "ONCE"),
    ])
    L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


# ---- multi-stage.ics:产品发布 T-14 → T+1,演示 v0.9 阶段/依赖/渠道/动作/模式/递归 ----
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
     "action": "checklist", "mode": "standard", "channel": "FEISHU",
     "ref": ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=launch-checklist;VERSION=1",
             "product=Floatboat 2.0")},
    {"stage": "t-7", "trigger": "-P7D", "desc": "T-7 生成社媒预热推文初稿",
     "action": "draft_content", "mode": "standard", "channel": "FEISHU",
     "depends": "t-14", "policy": "ALL_SUCCEEDED",
     "ref": ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=launch-teaser;VERSION=1",
             "product=Floatboat 2.0")},
    {"stage": "t-3", "trigger": "-P3D", "desc": "T-3 预发布环境全链路冒烟测试",
     "action": "report", "mode": "readonly", "channel": "WEBHOOK",
     "depends": "t-14", "policy": "ALL_SUCCEEDED",
     "ref": ("X-FLOATBOAT-OBJECTIVE",
             "对「Floatboat 2.0」预发布环境执行全链路冒烟测试，汇总通过/失败用例"
             "并标红阻断项。")},
    {"stage": "t-0", "trigger": "PT0S", "desc": "发布日 上线最终确认",
     "action": "reminder", "mode": "readonly", "channel": "FEISHU",
     "depends": "t-14,t-3", "policy": "ALL_SUCCEEDED",
     "ref": ("X-FLOATBOAT-OBJECTIVE",
             "发布日：推送上线检查清单的最终确认与值班联系人，确保各 owner 就位。")},
    {"stage": "t+1", "trigger": "P1D", "desc": "T+1 发布后 24h 指标复盘",
     "action": "report", "mode": "readonly", "channel": "FEISHU",
     "depends": "t-0", "policy": "ALL_FINISHED",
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
        ("X-FLOATBOAT-PROFILE-VERSION", PROFILE_VERSION),
        ("X-FLOATBOAT-EXPORT-PROFILE", "trusted-extended-feed"),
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
        ("X-FLOATBOAT-EXECUTION-MODE", "standard"),
        ("X-FLOATBOAT-URGENCY", "soft"),
        ("X-FLOATBOAT-INPUT-SOURCE", "API"),
        ("X-FLOATBOAT-INPUT-URI", "api://github/{{REPO}}"),
        ("X-FLOATBOAT-OUTPUT-CHANNEL", "FEISHU"),
        ("X-FLOATBOAT-OUTPUT-TARGET", "feishu://chat/{{CHAT_ID}}"),
        ("X-FLOATBOAT-ALERT-CHANNEL", "BARK"),
        # 结构化值里的 ; 按 §10.1 转义为 \;(引擎读取时解包)
        ("X-FLOATBOAT-RETRY-POLICY", "MAX=3\\;INTERVAL=5m\\;BACKOFF=exponential"),
        ("X-FLOATBOAT-TIMEOUT", "PT15M"),
        ("X-FLOATBOAT-DRY-RUN", "FALSE"),
        ("X-FLOATBOAT-RECUR-TYPE", "ONCE"),
    ])
    for s in MS_STAGES:
        L.append("BEGIN:VALARM")
        props = [
            ("UID", f"stage-{s['stage']}@floatboat.local"),
            ("ACTION", "DISPLAY"),
            (f"TRIGGER;RELATED=START", s["trigger"]),
            ("DESCRIPTION", s["desc"]),
            ("X-FLOATBOAT-STAGE-ID", s["stage"]),
            ("X-FLOATBOAT-STAGE-ACTION", s["action"]),
            s["ref"],
            ("X-FLOATBOAT-OUTPUT-CHANNEL", s["channel"]),
            ("X-FLOATBOAT-EXECUTION-MODE", s["mode"]),
        ]
        if "depends" in s:
            props.insert(6, ("X-FLOATBOAT-STAGE-DEPENDS-ON", s["depends"]))
            props.insert(7, ("X-FLOATBOAT-DEPENDENCY-POLICY", s["policy"]))
        emit(L, props)
        L.append("END:VALARM")
    L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


def build_threshold_trigger() -> str:
    L = ["BEGIN:VCALENDAR"]
    emit(L, [
        ("VERSION", "2.0"),
        ("PRODID", "-//Floatboat//Automation Calendar//EN"),
        ("CALSCALE", "GREGORIAN"),
        ("X-FLOATBOAT-EXPORT-SCHEMA", "calendar-event-extension"),
        ("X-FLOATBOAT-PROFILE-VERSION", PROFILE_VERSION),
        ("X-FLOATBOAT-EXPORT-PROFILE", "trusted-extended-feed"),
        ("X-FLOATBOAT-PROMPT-TEMPLATE;ID=air-quality-alert;VERSION=1;LANG=zh-CN",
         "当「{{city}}」空气质量超过阈值时，生成一份面向家庭的防护建议："
         "包括是否适合户外活动、净化器建议、老人儿童注意事项，并推送摘要。"),
    ])
    L.append("BEGIN:VEVENT")
    emit(L, [
        ("UID", "air-quality-threshold-beijing@floatboat.local"),
        ("DTSTAMP", "20260608T000000Z"),
        ("DTSTART;VALUE=DATE", "20260608"),
        ("DTEND;VALUE=DATE", "20260609"),
        ("SUMMARY", "北京空气质量阈值监控"),
        ("DESCRIPTION",
         "由 Floatboat.ai 自动化生成与同步\\n当 PM2.5 超过阈值且城市匹配时触发防护建议。"),
        ("X-FLOATBOAT-PROVIDER-KIND", "floatboat_calendar"),
        ("X-FLOATBOAT-EVENT-ID", "floatboat_calendar:air-quality-threshold-beijing"),
        ("X-FLOATBOAT-TASK-ID", "automation-task-air-quality"),
        ("X-FLOATBOAT-AUTOMATION-STATUS", "active"),
        ("X-FLOATBOAT-EXECUTION-MODE", "readonly"),
        ("X-FLOATBOAT-URGENCY", "soft"),
        ("X-FLOATBOAT-INPUT-SOURCE", "API"),
        ("X-FLOATBOAT-INPUT-URI", "api://air-quality/{{CITY_ID}}"),
        ("X-FLOATBOAT-TRIGGER-TYPE", "THRESHOLD"),
        ("X-FLOATBOAT-TRIGGER-CONDITION", 'pm25 > 75 AND city == "Beijing"'),
        ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=air-quality-alert;VERSION=1",
         "city=Beijing"),
        ("X-FLOATBOAT-OUTPUT-CHANNEL", "FEISHU,BARK"),
        ("X-FLOATBOAT-OUTPUT-TARGET", "feishu://chat/{{CHAT_ID}}"),
        ("X-FLOATBOAT-ALERT-CHANNEL", "BARK"),
        ("X-FLOATBOAT-TIMEOUT", "PT5M"),
        ("X-FLOATBOAT-DRY-RUN", "FALSE"),
        ("X-FLOATBOAT-RECUR-TYPE", "ONCE"),
    ])
    L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


def build_trend_trigger() -> str:
    L = ["BEGIN:VCALENDAR"]
    emit(L, [
        ("VERSION", "2.0"),
        ("PRODID", "-//Floatboat//Automation Calendar//EN"),
        ("CALSCALE", "GREGORIAN"),
        ("X-FLOATBOAT-EXPORT-SCHEMA", "calendar-event-extension"),
        ("X-FLOATBOAT-PROFILE-VERSION", PROFILE_VERSION),
        ("X-FLOATBOAT-EXPORT-PROFILE", "trusted-extended-feed"),
        ("X-FLOATBOAT-PROMPT-TEMPLATE;ID=air-quality-trend;VERSION=1;LANG=zh-CN",
         "当「{{city}}」空气质量持续恶化时，生成趋势解读：解释过去一小时均值、"
         "半小时增量、可能原因与接下来两小时的家庭防护建议。"),
    ])
    L.append("BEGIN:VEVENT")
    emit(L, [
        ("UID", "air-quality-trend-beijing@floatboat.local"),
        ("DTSTAMP", "20260608T000000Z"),
        ("DTSTART;VALUE=DATE", "20260608"),
        ("DTEND;VALUE=DATE", "20260609"),
        ("SUMMARY", "北京空气质量趋势监控"),
        ("DESCRIPTION",
         "由 Floatboat.ai 自动化生成与同步\\n当 PM2.5 一小时均值和半小时增量同时超阈值时触发。"),
        ("X-FLOATBOAT-PROVIDER-KIND", "floatboat_calendar"),
        ("X-FLOATBOAT-EVENT-ID", "floatboat_calendar:air-quality-trend-beijing"),
        ("X-FLOATBOAT-TASK-ID", "automation-task-air-quality-trend"),
        ("X-FLOATBOAT-AUTOMATION-STATUS", "active"),
        ("X-FLOATBOAT-EXECUTION-MODE", "readonly"),
        ("X-FLOATBOAT-URGENCY", "soft"),
        ("X-FLOATBOAT-INPUT-SOURCE", "API"),
        ("X-FLOATBOAT-INPUT-URI", "api://air-quality/{{CITY_ID}}"),
        ("X-FLOATBOAT-TRIGGER-TYPE", "THRESHOLD"),
        ("X-FLOATBOAT-TRIGGER-CONDITION",
         'AVG(pm25, PT1H) > 75 AND DELTA(pm25, PT30M) > 10 AND MATCHES(city, "^Bei")'),
        ("X-FLOATBOAT-OBJECTIVE-REF;TEMPLATE=air-quality-trend;VERSION=1",
         "city=Beijing"),
        ("X-FLOATBOAT-OUTPUT-CHANNEL", "FEISHU,BARK"),
        ("X-FLOATBOAT-OUTPUT-TARGET", "feishu://chat/{{CHAT_ID}}"),
        ("X-FLOATBOAT-ALERT-CHANNEL", "BARK"),
        ("X-FLOATBOAT-TIMEOUT", "PT5M"),
        ("X-FLOATBOAT-DRY-RUN", "FALSE"),
        ("X-FLOATBOAT-RECUR-TYPE", "ONCE"),
    ])
    L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


def stage_json(stage: dict[str, str]) -> dict[str, object]:
    ref_name, ref_value = stage["ref"]
    objective: dict[str, object]
    if ref_name.startswith("X-FLOATBOAT-OBJECTIVE-REF"):
        params = dict(
            part.split("=", 1) for part in ref_name.split(";")[1:]
            if "=" in part
        )
        objective = {
            "kind": "templateRef",
            "template": params["TEMPLATE"],
            "version": int(params.get("VERSION", "1")),
            "vars": dict(pair.split("=", 1) for pair in ref_value.split(",")),
        }
    else:
        objective = {"kind": "inline", "text": ref_value}

    out: dict[str, object] = {
        "id": stage["stage"],
        "uid": f"stage-{stage['stage']}@floatboat.local",
        "trigger": {
            "@type": "OffsetTrigger",
            "relativeTo": "start",
            "offset": stage["trigger"],
        },
        "description": stage["desc"],
        "action": stage["action"],
        "objective": objective,
        "outputChannels": split_token_list(stage["channel"]),
        "executionMode": stage["mode"],
    }
    if "depends" in stage:
        out["dependsOn"] = split_token_list(stage["depends"])
        out["dependencyPolicy"] = stage["policy"]
    return out


def build_jscalendar_multistage() -> str:
    data = {
        "@type": "Event",
        "uid": "launch-floatboat-2-0@floatboat.local",
        "title": "🚀 Floatboat 2.0 发布",
        "description": (
            "由 Floatboat.ai 自动化生成与同步\n多阶段发布流程："
            "T-14 检查清单 → T-7 预热 → T-3 冒烟 → 发布日 → T+1 复盘"
        ),
        "start": "2026-06-18T02:00:00",
        "timeZone": "Etc/UTC",
        "duration": "PT1H",
        "prodId": "-//Floatboat//Automation Calendar//EN",
        "x-floatboat": {
            "exportSchema": "calendar-event-extension",
            "profileVersion": int(PROFILE_VERSION),
            "exportProfile": "trusted-extended-feed",
            "providerKind": "floatboat_calendar",
            "eventId": "floatboat_calendar:launch-floatboat-2-0",
            "taskId": "automation-task-launch200",
            "automationStatus": "active",
            "executionMode": "standard",
            "urgency": "soft",
            "input": {
                "source": "API",
                "uri": "api://github/{{REPO}}",
            },
            "output": {
                "channels": ["FEISHU"],
                "target": "feishu://chat/{{CHAT_ID}}",
                "alertChannel": "BARK",
            },
            "retryPolicy": {
                "max": 3,
                "interval": "PT5M",
                "backoff": "exponential",
            },
            "timeout": "PT15M",
            "dryRun": False,
            "recurType": "ONCE",
            "promptTemplates": [
                {"id": tid, "version": 1, "lang": "zh-CN", "body": body}
                for tid, body in MS_TEMPLATES
            ],
            "stages": [stage_json(stage) for stage in MS_STAGES],
        },
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_schema_alignment() -> str:
    data = {
        "document": "FB-ICAL-AUTO",
        "specificationVersion": f"0.{PROFILE_VERSION}",
        "profileIdentifier": "calendar-event-extension",
        "profileVersion": int(PROFILE_VERSION),
        "exportProfiles": {
            "publicSnapshot": {
                "description": "User-downloadable or shareable .ics snapshot. It preserves presentation and safe declarative automation fields, but omits internal IDs, workspace context, and runtime state.",
                "mayEmitPolicies": ["public-snapshot-allowed"],
            },
            "trustedExtendedFeed": {
                "description": "Floatboat-controlled extended feed or signed partner channel. It may carry opaque identity fields needed for re-binding and dedupe.",
                "mayEmitPolicies": ["public-snapshot-allowed", "trusted-feed-only"],
            },
        },
        "canonicalExecutionMode": {
            "values": ["readonly", "standard"],
            "legacyAliases": {
                "READONLY": "readonly",
                "ASSIST": "standard",
                "AUTONOMOUS": "standard",
            },
            "note": "Fine-grained autonomy is controlled by source-of-truth trust policies and actionCapabilities, not by .ics alone.",
        },
        "fields": SCHEMA_ALIGNMENT_FIELDS,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def minimal_ics(export_profile: str | None, extra_props: list[tuple[str, str]]) -> str:
    L = ["BEGIN:VCALENDAR"]
    props = [
        ("VERSION", "2.0"),
        ("PRODID", "-//Floatboat//Automation Calendar//EN"),
        ("CALSCALE", "GREGORIAN"),
        ("X-FLOATBOAT-EXPORT-SCHEMA", "calendar-event-extension"),
        ("X-FLOATBOAT-PROFILE-VERSION", PROFILE_VERSION),
    ]
    if export_profile is not None:
        props.append(("X-FLOATBOAT-EXPORT-PROFILE", export_profile))
    emit(L, props)
    L.append("BEGIN:VEVENT")
    emit(L, [
        ("UID", "negative-fixture@floatboat.local"),
        ("DTSTAMP", "20260608T000000Z"),
        ("DTSTART", "20260615T010000Z"),
        ("SUMMARY", "Negative fixture"),
        ("X-FLOATBOAT-PROVIDER-KIND", "floatboat_calendar"),
        *extra_props,
    ])
    L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return CRLF.join(L) + CRLF


def merge_json(base: dict[str, object], extra: dict[str, object]) -> dict[str, object]:
    out = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge_json(out[key], value)  # type: ignore[arg-type]
        else:
            out[key] = value
    return out


def minimal_jscalendar(export_profile: str | None,
                       extra_floatboat: dict[str, object]) -> dict[str, object]:
    fb: dict[str, object] = {
        "exportSchema": "calendar-event-extension",
        "profileVersion": int(PROFILE_VERSION),
        "providerKind": "floatboat_calendar",
    }
    if export_profile is not None:
        fb["exportProfile"] = export_profile
    fb = merge_json(fb, extra_floatboat)
    return {
        "@type": "Event",
        "uid": "negative-fixture@floatboat.local",
        "title": "Negative fixture",
        "start": "2026-06-15T01:00:00",
        "timeZone": "Etc/UTC",
        "duration": "PT1H",
        "x-floatboat": fb,
    }


def negative_export_profile_fixtures() -> list[dict[str, object]]:
    return [
        {
            "name": "public-snapshot-leaks-task-id",
            "description": "public-snapshot must not emit trusted-feed-only task IDs",
            "ics": minimal_ics(
                "public-snapshot",
                [("X-FLOATBOAT-TASK-ID", "automation-task-leaked")],
            ),
            "expectedErrors": ["X-FLOATBOAT-TASK-ID"],
        },
        {
            "name": "trusted-feed-leaks-runtime-state",
            "description": "trusted-extended-feed must still omit forbidden runtime state",
            "ics": minimal_ics(
                "trusted-extended-feed",
                [("X-FLOATBOAT-LAST-RUN-STATUS", "failed")],
            ),
            "expectedErrors": ["X-FLOATBOAT-LAST-RUN-STATUS"],
        },
        {
            "name": "missing-export-profile",
            "description": "profile-version 12 snapshots should declare an export profile",
            "ics": minimal_ics(None, []),
            "expectedErrors": ["X-FLOATBOAT-EXPORT-PROFILE"],
        },
    ]


def negative_jscalendar_fixtures() -> list[dict[str, object]]:
    return [
        {
            "name": "jscalendar-public-snapshot-leaks-task-id",
            "description": "JSCalendar public-snapshot must not emit trusted-feed-only task IDs",
            "json": minimal_jscalendar(
                "public-snapshot",
                {"taskId": "automation-task-leaked"},
            ),
            "expectedErrors": ["x-floatboat.taskId"],
            "validator": "jscalendar-export-profile",
        },
        {
            "name": "jscalendar-trusted-feed-leaks-runtime-state",
            "description": "JSCalendar trusted feeds must still omit runtime state",
            "json": minimal_jscalendar(
                "trusted-extended-feed",
                {"lastRunStatus": "failed"},
            ),
            "expectedErrors": ["x-floatboat.lastRunStatus"],
            "validator": "jscalendar-export-profile",
        },
        {
            "name": "jscalendar-missing-export-profile",
            "description": "JSCalendar projections must declare an export profile",
            "json": minimal_jscalendar(None, {}),
            "expectedErrors": ["x-floatboat.exportProfile"],
            "validator": "jscalendar-export-profile",
        },
        {
            "name": "jscalendar-input-uri-missing-placeholder",
            "description": "JSCalendar input.uri must contain a server-injected placeholder",
            "json": minimal_jscalendar(
                "public-snapshot",
                {"input": {"uri": "api://air-quality/beijing"}},
            ),
            "expectedErrors": ["x-floatboat.input.uri:missing-placeholder"],
            "validator": "jscalendar-security-placeholders",
        },
        {
            "name": "jscalendar-input-uri-leaks-token",
            "description": "JSCalendar input.uri must not include token-like query parameters",
            "json": minimal_jscalendar(
                "public-snapshot",
                {"input": {"uri": "https://api.example.com/feed?token=abc123&city={{CITY_ID}}"}},
            ),
            "expectedErrors": ["x-floatboat.input.uri:secret-query"],
            "validator": "jscalendar-security-placeholders",
        },
        {
            "name": "jscalendar-output-target-raw-webhook",
            "description": "JSCalendar output.target must not expose raw hook/webhook HTTPS URLs",
            "json": minimal_jscalendar(
                "trusted-extended-feed",
                {"output": {"target": "https://hooks.example.com/{{WEBHOOK_ID}}"}},
            ),
            "expectedErrors": ["x-floatboat.output.target:raw-webhook-url"],
            "validator": "jscalendar-security-placeholders",
        },
    ]


def negative_security_fixtures() -> list[dict[str, object]]:
    return [
        {
            "name": "input-uri-missing-placeholder",
            "description": "INPUT-URI must contain a server-injected placeholder",
            "ics": minimal_ics(
                "public-snapshot",
                [("X-FLOATBOAT-INPUT-URI", "api://air-quality/beijing")],
            ),
            "expectedErrors": ["X-FLOATBOAT-INPUT-URI:missing-placeholder"],
        },
        {
            "name": "input-uri-leaks-token",
            "description": "INPUT-URI must not include token-like query parameters",
            "ics": minimal_ics(
                "public-snapshot",
                [("X-FLOATBOAT-INPUT-URI", "https://api.example.com/feed?token=abc123&city={{CITY_ID}}")],
            ),
            "expectedErrors": ["X-FLOATBOAT-INPUT-URI:secret-query"],
        },
        {
            "name": "output-target-raw-webhook",
            "description": "OUTPUT-TARGET must not expose raw hook/webhook HTTPS URLs",
            "ics": minimal_ics(
                "trusted-extended-feed",
                [("X-FLOATBOAT-OUTPUT-TARGET", "https://hooks.example.com/x/y/z")],
            ),
            "expectedErrors": [
                "X-FLOATBOAT-OUTPUT-TARGET:missing-placeholder",
                "X-FLOATBOAT-OUTPUT-TARGET:raw-webhook-url",
            ],
        },
    ]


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


def valarms(lines: list[str]) -> list[list[str]]:
    """切出所有 VALARM 的属性行,用于校验阶段依赖图。"""
    blocks, cur = [], None
    for ln in lines:
        if ln == "BEGIN:VALARM":
            cur = []
        elif ln == "END:VALARM":
            blocks.append(cur)
            cur = None
        elif cur is not None:
            cur.append(ln)
    return blocks


def prop(block: list[str], name: str):
    for ln in block:
        head, _, val = ln.partition(":")
        if head.split(";")[0] == name:
            return head, val
    return None, None


class ConditionError(ValueError):
    pass


class ConditionParser:
    WINDOW_FUNCTIONS = {"AVG", "MIN", "MAX", "SUM", "COUNT", "DELTA", "RATE"}
    BOOLEAN_FUNCTIONS = {"MATCHES"}
    RESERVED_WORDS = {
        "AND", "OR", "EXISTS", "CONTAINS", "true", "false",
        *WINDOW_FUNCTIONS, *BOOLEAN_FUNCTIONS,
    }

    def __init__(self, tokens: list[str]):
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise ConditionError("unexpected end of expression")
        self.pos += 1
        return token

    def expect(self, token: str) -> None:
        got = self.take()
        if got != token:
            raise ConditionError(f"expected {token}, got {got}")

    def parse(self) -> None:
        self.parse_or()
        if self.peek() is not None:
            raise ConditionError(f"unexpected token {self.peek()}")

    def parse_or(self) -> None:
        self.parse_and()
        while self.peek() == "OR":
            self.take()
            self.parse_and()

    def parse_and(self) -> None:
        self.parse_primary()
        while self.peek() == "AND":
            self.take()
            self.parse_primary()

    def parse_primary(self) -> None:
        if self.peek() == "(":
            self.take()
            self.parse_or()
            self.expect(")")
            return
        if self.peek() == "EXISTS":
            self.take()
            self.parse_path()
            return
        if self.peek() in self.BOOLEAN_FUNCTIONS:
            self.parse_boolean_function()
            return
        self.parse_value_expr()
        op = self.take()
        if op not in {"==", "!=", ">=", "<=", ">", "<", "CONTAINS"}:
            raise ConditionError(f"invalid operator {op}")
        self.parse_literal()

    def parse_value_expr(self) -> None:
        if self.peek() in self.WINDOW_FUNCTIONS:
            self.parse_window_function()
        else:
            self.parse_path()

    def parse_window_function(self) -> None:
        fn = self.take()
        self.expect("(")
        self.parse_path()
        self.expect(",")
        self.parse_duration()
        self.expect(")")

    def parse_boolean_function(self) -> None:
        fn = self.take()
        if fn != "MATCHES":
            raise ConditionError(f"invalid boolean function {fn}")
        self.expect("(")
        self.parse_path()
        self.expect(",")
        self.parse_quoted_string()
        self.expect(")")

    def parse_path(self) -> None:
        token = self.take()
        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)*", token
        ):
            raise ConditionError(f"invalid path {token}")
        if token in self.RESERVED_WORDS:
            raise ConditionError(f"reserved word cannot be a path: {token}")

    def parse_duration(self) -> None:
        token = self.take()
        if not re.fullmatch(
            r"P(?=[A-Z0-9]*\d)(?:\d+Y)?(?:\d+M)?(?:\d+W)?(?:\d+D)?"
            r"(?:T(?:\d+H)?(?:\d+M)?(?:\d+S)?)?",
            token,
        ):
            raise ConditionError(f"invalid duration {token}")

    def parse_quoted_string(self) -> None:
        token = self.take()
        if not re.fullmatch(r'"(?:\\.|[^"\\])*"', token):
            raise ConditionError(f"invalid quoted string {token}")

    def parse_literal(self) -> None:
        token = self.take()
        if token in {"true", "false"}:
            return
        if re.fullmatch(r"-?\d+(?:\.\d+)?", token):
            return
        if re.fullmatch(r'"(?:\\.|[^"\\])*"', token):
            return
        raise ConditionError(f"invalid literal {token}")


def tokenize_condition(expr: str) -> list[str]:
    tokens, pos = [], 0
    while pos < len(expr):
        match = COND_TOKEN_RE.match(expr, pos)
        if not match:
            if expr[pos:].strip() == "":
                break
            raise ConditionError(f"cannot tokenize near: {expr[pos:pos + 20]}")
        tokens.append(match.group(1))
        pos = match.end()
    if not tokens:
        raise ConditionError("empty condition")
    return tokens


def validate_condition(expr: str) -> None:
    ConditionParser(tokenize_condition(expr)).parse()


def expand(template: str, ref_value: str) -> str:
    out = template
    for pair in ref_value.split(","):
        k, _, v = pair.partition("=")
        out = out.replace("{{" + k.strip() + "}}", v)
    return out


def split_token_list(value: str) -> list[str]:
    return [part.strip() for part in value.split(",")]


def schema_properties_for_policy(policies: set[str]) -> set[str]:
    props: set[str] = set()
    for field in SCHEMA_ALIGNMENT_FIELDS:
        if field.get("exportPolicy") not in policies:
            continue
        for key in ("iCalendarProperty", "legacyIcalendarProperty"):
            raw = field.get(key)
            if isinstance(raw, str):
                props.add(raw)
            elif isinstance(raw, list):
                props.update(item for item in raw if isinstance(item, str))
    return {item for item in props if item.startswith("X-FLOATBOAT-")}


def schema_jscalendar_paths_for_policy(policies: set[str]) -> set[str]:
    paths: set[str] = set()
    for field in SCHEMA_ALIGNMENT_FIELDS:
        if field.get("exportPolicy") not in policies:
            continue
        raw = field.get("jsCalendarPath")
        if isinstance(raw, str):
            for part in raw.split(" / "):
                part = part.strip()
                if part and "[]" not in part:
                    paths.add(part)
    return paths


def get_json_path(obj: object, path: str) -> tuple[bool, object]:
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def find_json_keys(obj: object, names: set[str], prefix: str = "") -> list[str]:
    matches: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            path = f"{prefix}.{key}" if prefix else key
            if key in names:
                matches.append(path)
            matches.extend(find_json_keys(value, names, path))
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            matches.extend(find_json_keys(value, names, f"{prefix}[{idx}]"))
    return matches


def jscalendar_export_profile_errors(data: dict[str, object]) -> list[str]:
    fb = data.get("x-floatboat")
    if not isinstance(fb, dict):
        return ["x-floatboat"]

    profile = fb.get("exportProfile")
    valid_profiles = {"public-snapshot", "trusted-extended-feed"}
    if profile not in valid_profiles:
        return ["x-floatboat.exportProfile"]

    disallowed_policies = {"forbidden-runtime-state", "source-of-truth-only"}
    if profile == "public-snapshot":
        disallowed_policies.add("trusted-feed-only")

    errors: list[str] = []
    for path in schema_jscalendar_paths_for_policy(disallowed_policies):
        present, _ = get_json_path(data, path)
        if present:
            errors.append(path)

    forbidden_keys = JS_RUNTIME_STATE_KEYS | JS_SOURCE_OF_TRUTH_KEYS
    errors.extend(find_json_keys(fb, forbidden_keys, "x-floatboat"))
    return sorted(set(errors))


def jscalendar_security_errors(data: dict[str, object]) -> list[str]:
    errors: list[str] = []
    for path in ("x-floatboat.input.uri", "x-floatboat.output.target"):
        present, value = get_json_path(data, path)
        if not present:
            continue
        if not isinstance(value, str):
            errors.append(f"{path}:not-string")
            continue
        if not PLACEHOLDER_RE.search(value):
            errors.append(f"{path}:missing-placeholder")
        if SECRET_QUERY_RE.search(value):
            errors.append(f"{path}:secret-query")
        if path == "x-floatboat.output.target" and RAW_WEBHOOK_RE.search(value):
            errors.append(f"{path}:raw-webhook-url")
    return errors


def validate_line_lengths() -> bool:
    """生成产物必须满足 RFC 5545 75 字节折行硬约束。"""
    ok = True
    for fname in GENERATED_ICS_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f.read().split("\n"), 1):
                line = line.rstrip("\r")
                if len(line.encode("utf-8")) > 75:
                    print(f"  [FAIL] {fname}:{i} 物理行 > 75 字节")
                    ok = False
    if ok:
        print("  [PASS] generated .ics content lines <= 75 octets")
    return ok


def validate_multistage_dependencies() -> bool:
    """校验 multi-stage.ics 的阶段依赖引用存在、策略合法且无环。"""
    valid_policies = {"ALL_SUCCEEDED", "ALL_FINISHED", "ANY_SUCCEEDED"}
    path = os.path.join(EXAMPLES, "multi-stage.ics")
    with open(path, encoding="utf-8") as f:
        alarms = valarms(unfold(f.read()))

    ok = True
    deps: dict[str, list[str]] = {}
    for block in alarms:
        _, stage_id = prop(block, "X-FLOATBOAT-STAGE-ID")
        _, dep_value = prop(block, "X-FLOATBOAT-STAGE-DEPENDS-ON")
        _, policy = prop(block, "X-FLOATBOAT-DEPENDENCY-POLICY")
        if not stage_id:
            print("  [FAIL] VALARM missing X-FLOATBOAT-STAGE-ID")
            ok = False
            continue
        if stage_id in deps:
            print(f"  [FAIL] duplicate stage id: {stage_id}")
            ok = False
        if not TOKEN_RE.fullmatch(stage_id):
            print(f"  [FAIL] {stage_id} is not an ASCII token stage id")
            ok = False

        refs = split_token_list(dep_value) if dep_value else []
        if any(ref == "" for ref in refs):
            print(f"  [FAIL] {stage_id} has an empty dependency token")
            ok = False
        refs = [ref for ref in refs if ref]
        for ref in refs:
            if not TOKEN_RE.fullmatch(ref):
                print(f"  [FAIL] {stage_id} has invalid dependency token: {ref}")
                ok = False
        deps[stage_id] = refs
        if policy and policy not in valid_policies:
            print(f"  [FAIL] {stage_id} invalid dependency policy: {policy}")
            ok = False

    for stage_id, refs in deps.items():
        for ref in refs:
            if ref not in deps:
                print(f"  [FAIL] {stage_id} depends on missing stage: {ref}")
                ok = False

    visiting, visited = set(), set()

    def dfs(stage_id: str, path: list[str]) -> None:
        nonlocal ok
        if stage_id in visited:
            return
        if stage_id in visiting:
            cycle = " -> ".join(path + [stage_id])
            print(f"  [FAIL] dependency cycle: {cycle}")
            ok = False
            return
        visiting.add(stage_id)
        for ref in deps.get(stage_id, []):
            dfs(ref, path + [stage_id])
        visiting.remove(stage_id)
        visited.add(stage_id)

    for stage_id in deps:
        dfs(stage_id, [])

    if ok:
        print("  [PASS] stage dependency graph is valid and acyclic")
    return ok


def validate_stage_actions() -> bool:
    """校验 STAGE-ACTION 使用 v0.5 核心词表或实验 token。"""
    ok = True
    path = os.path.join(EXAMPLES, "multi-stage.ics")
    with open(path, encoding="utf-8") as f:
        alarms = valarms(unfold(f.read()))
    for block in alarms:
        _, stage_id = prop(block, "X-FLOATBOAT-STAGE-ID")
        _, action = prop(block, "X-FLOATBOAT-STAGE-ACTION")
        if not action:
            continue
        if action in CORE_STAGE_ACTIONS:
            continue
        if EXPERIMENTAL_STAGE_ACTION_RE.fullmatch(action):
            continue
        print(f"  [FAIL] {stage_id} invalid STAGE-ACTION: {action}")
        ok = False
    if ok:
        print("  [PASS] stage actions match the v0.5 registry")
    return ok


def validate_jscalendar_projection() -> bool:
    """校验 JSCalendar projection 与 multi-stage.ics 的关键自动化结构一致。"""
    ok = True
    json_path = os.path.join(EXAMPLES, "jscalendar-multi-stage.json")
    ics_path = os.path.join(EXAMPLES, "multi-stage.ics")
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    with open(ics_path, encoding="utf-8") as f:
        alarms = valarms(unfold(f.read()))

    if data.get("@type") != "Event":
        print("  [FAIL] JSCalendar projection @type must be Event")
        ok = False
    fb = data.get("x-floatboat")
    if not isinstance(fb, dict):
        print("  [FAIL] JSCalendar projection missing x-floatboat object")
        return False
    if fb.get("exportSchema") != "calendar-event-extension":
        print("  [FAIL] JSCalendar projection exportSchema mismatch")
        ok = False
    if fb.get("profileVersion") != int(PROFILE_VERSION):
        print("  [FAIL] JSCalendar projection profileVersion mismatch")
        ok = False
    if fb.get("exportProfile") != "trusted-extended-feed":
        print("  [FAIL] JSCalendar projection exportProfile mismatch")
        ok = False

    ics_stages: dict[str, dict[str, object]] = {}
    for block in alarms:
        _, stage_id = prop(block, "X-FLOATBOAT-STAGE-ID")
        _, action = prop(block, "X-FLOATBOAT-STAGE-ACTION")
        _, depends = prop(block, "X-FLOATBOAT-STAGE-DEPENDS-ON")
        _, policy = prop(block, "X-FLOATBOAT-DEPENDENCY-POLICY")
        _, mode = prop(block, "X-FLOATBOAT-EXECUTION-MODE")
        _, channel = prop(block, "X-FLOATBOAT-OUTPUT-CHANNEL")
        if stage_id:
            ics_stages[stage_id] = {
                "action": action,
                "dependsOn": split_token_list(depends) if depends else [],
                "dependencyPolicy": policy,
                "executionMode": mode,
                "outputChannels": split_token_list(channel) if channel else [],
            }

    json_stages = fb.get("stages")
    if not isinstance(json_stages, list):
        print("  [FAIL] JSCalendar projection x-floatboat.stages must be a list")
        return False
    json_by_id = {
        stage.get("id"): stage for stage in json_stages
        if isinstance(stage, dict)
    }
    if set(json_by_id) != set(ics_stages):
        print("  [FAIL] JSCalendar projection stage ids differ from multi-stage.ics")
        ok = False

    for stage_id, ics_stage in ics_stages.items():
        js_stage = json_by_id.get(stage_id)
        if not js_stage:
            continue
        for key in ("action", "executionMode", "outputChannels"):
            if js_stage.get(key) != ics_stage[key]:
                print(f"  [FAIL] JSCalendar projection {stage_id}.{key} mismatch")
                ok = False
        if js_stage.get("dependsOn", []) != ics_stage["dependsOn"]:
            print(f"  [FAIL] JSCalendar projection {stage_id}.dependsOn mismatch")
            ok = False
        expected_policy = ics_stage["dependencyPolicy"]
        if expected_policy and js_stage.get("dependencyPolicy") != expected_policy:
            print(f"  [FAIL] JSCalendar projection {stage_id}.dependencyPolicy mismatch")
            ok = False

    if ok:
        print("  [PASS] JSCalendar projection matches the multi-stage automation structure")
    return ok


def validate_jscalendar_export_security() -> bool:
    """校验生成的 JSCalendar projection 遵守与 .ics 相同的导出/安全边界。"""
    ok = True
    for fname in GENERATED_JSCALENDAR_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        errors = (
            jscalendar_export_profile_errors(data)
            + jscalendar_security_errors(data)
        )
        if errors:
            print(f"  [FAIL] {fname} JSCalendar boundary errors: {', '.join(errors)}")
            ok = False
    if ok:
        print("  [PASS] generated JSCalendar projections satisfy export/security boundaries")
    return ok


def validate_schema_alignment() -> bool:
    """校验 v0.12 schema 对齐清单覆盖关键内部字段与导出策略。"""
    ok = True
    path = os.path.join(EXAMPLES, "schema-alignment.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    if data.get("specificationVersion") != f"0.{PROFILE_VERSION}":
        print("  [FAIL] schema alignment specificationVersion mismatch")
        ok = False
    if data.get("profileVersion") != int(PROFILE_VERSION):
        print("  [FAIL] schema alignment profileVersion mismatch")
        ok = False
    if data.get("profileIdentifier") != "calendar-event-extension":
        print("  [FAIL] schema alignment profileIdentifier mismatch")
        ok = False

    fields = data.get("fields")
    if not isinstance(fields, list):
        print("  [FAIL] schema alignment fields must be a list")
        return False

    seen: set[str] = set()
    for field in fields:
        if not isinstance(field, dict):
            print("  [FAIL] schema alignment field entry must be an object")
            ok = False
            continue
        internal_name = field.get("internalName")
        if not isinstance(internal_name, str) or not internal_name:
            print("  [FAIL] schema alignment field missing internalName")
            ok = False
            continue
        if internal_name in seen:
            print(f"  [FAIL] duplicate schema alignment internalName: {internal_name}")
            ok = False
        seen.add(internal_name)

        policy = field.get("exportPolicy")
        if policy not in SCHEMA_EXPORT_POLICIES:
            print(f"  [FAIL] {internal_name} invalid exportPolicy: {policy}")
            ok = False
        if policy == "forbidden-runtime-state" and field.get("iCalendarProperty"):
            print(f"  [FAIL] {internal_name} must not define an emit-ready iCalendarProperty")
            ok = False
        if not isinstance(field.get("notes"), str) or not field["notes"]:
            print(f"  [FAIL] {internal_name} missing notes")
            ok = False

    missing = sorted(REQUIRED_ALIGNMENT_INTERNALS - seen)
    for internal_name in missing:
        print(f"  [FAIL] schema alignment missing required internal field: {internal_name}")
        ok = False

    modes = data.get("canonicalExecutionMode", {}).get("values")
    if modes != ["readonly", "standard"]:
        print("  [FAIL] canonical execution modes must be readonly and standard")
        ok = False

    if ok:
        print("  [PASS] schema alignment covers v0.12 internal/export policies")
    return ok


def export_profile_errors(raw: str) -> list[str]:
    lines = unfold(raw)
    _, profile = prop(lines, "X-FLOATBOAT-EXPORT-PROFILE")
    trusted_only = schema_properties_for_policy({"trusted-feed-only"})
    forbidden = schema_properties_for_policy({"forbidden-runtime-state"})
    public_disallowed = trusted_only | forbidden
    valid_profiles = {"public-snapshot", "trusted-extended-feed"}

    errors: list[str] = []
    if profile not in valid_profiles:
        errors.append("X-FLOATBOAT-EXPORT-PROFILE")
        return errors

    present = {line.split(":", 1)[0].split(";", 1)[0] for line in lines}
    disallowed = forbidden if profile == "trusted-extended-feed" else public_disallowed
    errors.extend(sorted(present & disallowed))
    return errors


def security_errors(raw: str) -> list[str]:
    errors: list[str] = []
    for line in unfold(raw):
        name, _, value = line.partition(":")
        prop_name = name.split(";", 1)[0]
        if prop_name not in {"X-FLOATBOAT-INPUT-URI", "X-FLOATBOAT-OUTPUT-TARGET"}:
            continue
        if not PLACEHOLDER_RE.search(value):
            errors.append(f"{prop_name}:missing-placeholder")
        if SECRET_QUERY_RE.search(value):
            errors.append(f"{prop_name}:secret-query")
        if prop_name == "X-FLOATBOAT-OUTPUT-TARGET" and RAW_WEBHOOK_RE.search(value):
            errors.append(f"{prop_name}:raw-webhook-url")
    return errors


def validate_export_profiles() -> bool:
    """校验生成的 .ics 是否符合其声明的 EXPORT-PROFILE。"""
    ok = True

    for fname in GENERATED_ICS_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            errors = export_profile_errors(f.read())
        if errors:
            print(f"  [FAIL] {fname} export-profile errors: {', '.join(errors)}")
            ok = False

    if ok:
        print("  [PASS] generated .ics files satisfy their export profiles")
    return ok


def validate_security_placeholders() -> bool:
    """校验生成 .ics 中 URI/target 字段不泄漏真实目标或密钥。"""
    ok = True
    for fname in GENERATED_ICS_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            errors = security_errors(f.read())
        if errors:
            print(f"  [FAIL] {fname} security errors: {', '.join(errors)}")
            ok = False
    if ok:
        print("  [PASS] generated .ics URI/target fields use safe placeholders")
    return ok


def validate_output_target_channel_coupling() -> bool:
    """校验:凡声明 OUTPUT-TARGET 的 VEVENT/VALARM 必带非空 OUTPUT-CHANNEL。

    v0.12 选项 B:OUTPUT-TARGET 仅是主(首个)渠道的可选提示,脱离 OUTPUT-CHANNEL
    即无意义;其余渠道的目标由事实源按渠道 token 解析(SPEC 5.2.5)。
    """
    ok = True
    for fname in GENERATED_ICS_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            lines = unfold(f.read())
        blocks = ([("VEVENT", b) for b in vevents(lines)]
                  + [("VALARM", b) for b in valarms(lines)])
        for kind, block in blocks:
            _, target = prop(block, "X-FLOATBOAT-OUTPUT-TARGET")
            if target is None:
                continue
            _, channel = prop(block, "X-FLOATBOAT-OUTPUT-CHANNEL")
            channels = [c for c in (split_token_list(channel) if channel else []) if c]
            if not channels:
                print(f"  [FAIL] {fname} {kind} declares OUTPUT-TARGET without OUTPUT-CHANNEL")
                ok = False
    if ok:
        print("  [PASS] OUTPUT-TARGET only appears with a non-empty OUTPUT-CHANNEL")
    return ok


def conformance_cases() -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []
    for fname in GENERATED_ICS_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            raw = f.read()
            errors = export_profile_errors(raw) + security_errors(raw)
        cases.append({
            "name": fname,
            "format": "ics",
            "kind": "positive",
            "expectedValid": True,
            "actualValid": not errors,
            "errors": errors,
        })
    for fname in GENERATED_JSCALENDAR_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        errors = (
            jscalendar_export_profile_errors(data)
            + jscalendar_security_errors(data)
        )
        cases.append({
            "name": fname,
            "format": "jscalendar",
            "kind": "positive",
            "expectedValid": True,
            "actualValid": not errors,
            "errors": errors,
        })
    for fixture in negative_export_profile_fixtures():
        errors = export_profile_errors(fixture["ics"]) + security_errors(fixture["ics"])
        expected = set(fixture["expectedErrors"])
        cases.append({
            "name": fixture["name"],
            "format": "ics",
            "kind": "negative",
            "validator": "export-profile",
            "description": fixture["description"],
            "expectedValid": False,
            "actualValid": not errors,
            "expectedErrors": sorted(expected),
            "errors": errors,
            "matchedExpectedErrors": sorted(expected & set(errors)),
        })
    for fixture in negative_security_fixtures():
        errors = export_profile_errors(fixture["ics"]) + security_errors(fixture["ics"])
        expected = set(fixture["expectedErrors"])
        cases.append({
            "name": fixture["name"],
            "format": "ics",
            "kind": "negative",
            "validator": "security-placeholders",
            "description": fixture["description"],
            "expectedValid": False,
            "actualValid": not errors,
            "expectedErrors": sorted(expected),
            "errors": errors,
            "matchedExpectedErrors": sorted(expected & set(errors)),
        })
    for fixture in negative_jscalendar_fixtures():
        errors = (
            jscalendar_export_profile_errors(fixture["json"])
            + jscalendar_security_errors(fixture["json"])
        )
        expected = set(fixture["expectedErrors"])
        cases.append({
            "name": fixture["name"],
            "format": "jscalendar",
            "kind": "negative",
            "validator": fixture["validator"],
            "description": fixture["description"],
            "expectedValid": False,
            "actualValid": not errors,
            "expectedErrors": sorted(expected),
            "errors": errors,
            "matchedExpectedErrors": sorted(expected & set(errors)),
        })
    return cases


def validate_negative_conformance_fixtures() -> bool:
    """校验内置负例确实被拒绝,避免校验器只会放行正例。"""
    ok = True
    for case in conformance_cases():
        if case["kind"] == "positive":
            if not case["actualValid"]:
                print(f"  [FAIL] positive case {case['name']} failed: {case['errors']}")
                ok = False
            continue
        expected = set(case["expectedErrors"])
        matched = set(case["matchedExpectedErrors"])
        if case["actualValid"] or matched != expected:
            print(f"  [FAIL] negative case {case['name']} did not fail as expected")
            ok = False
    if ok:
        print("  [PASS] iCalendar/JSCalendar export-profile/security negative fixtures are rejected")
    return ok


def build_conformance_report() -> str:
    cases = conformance_cases()
    data = {
        "document": "FB-ICAL-AUTO",
        "specificationVersion": f"0.{PROFILE_VERSION}",
        "profileVersion": int(PROFILE_VERSION),
        "generatedAt": "2026-06-08T00:00:00Z",
        "summary": {
            "total": len(cases),
            "positive": sum(1 for case in cases if case["kind"] == "positive"),
            "negative": sum(1 for case in cases if case["kind"] == "negative"),
            "passed": sum(
                1 for case in cases
                if (
                    case["actualValid"] is case["expectedValid"]
                    and (
                        case["kind"] == "positive"
                        or set(case["matchedExpectedErrors"]) == set(case["expectedErrors"])
                    )
                )
            ),
        },
        "cases": cases,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def validate_trigger_conditions() -> bool:
    """校验非时间触发事件的 TRIGGER-CONDITION 符合 v0.7 语法。"""
    ok = True
    for fname in GENERATED_ICS_FILES:
        path = os.path.join(EXAMPLES, fname)
        with open(path, encoding="utf-8") as f:
            events = vevents(unfold(f.read()))
        for block in events:
            _, uid = prop(block, "UID")
            _, trigger_type = prop(block, "X-FLOATBOAT-TRIGGER-TYPE")
            _, condition = prop(block, "X-FLOATBOAT-TRIGGER-CONDITION")
            if trigger_type and trigger_type != "TIME":
                if not condition:
                    print(f"  [FAIL] {uid} missing TRIGGER-CONDITION")
                    ok = False
                    continue
                try:
                    validate_condition(condition)
                except ConditionError as exc:
                    print(f"  [FAIL] {uid} invalid condition: {exc}")
                    ok = False
    if ok:
        print("  [PASS] non-time trigger conditions match the v0.7 grammar")
    return ok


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
                           ("public-snapshot.ics", build_public_snapshot),
                           ("multi-stage.ics", build_multistage),
                           ("threshold-trigger.ics", build_threshold_trigger),
                           ("trend-trigger.ics", build_trend_trigger),
                           ("jscalendar-multi-stage.json", build_jscalendar_multistage),
                           ("schema-alignment.json", build_schema_alignment),
                           (CONFORMANCE_REPORT, build_conformance_report)):
        path = os.path.join(EXAMPLES, fname)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(builder())
        print(f"wrote {path}")

    print("\n折行校验 (generated .ics lines <= 75 octets):")
    ok_lengths = validate_line_lengths()

    print("\n依赖图校验 (multi-stage.ics):")
    ok_deps = validate_multistage_dependencies()

    print("\n阶段动作校验 (multi-stage.ics STAGE-ACTION):")
    ok_actions = validate_stage_actions()

    print("\nJSCalendar 映射校验 (jscalendar-multi-stage.json):")
    ok_jscalendar = validate_jscalendar_projection()

    print("\nJSCalendar 导出/安全边界校验:")
    ok_jscalendar_boundaries = validate_jscalendar_export_security()

    print("\nSchema 对齐校验 (schema-alignment.json):")
    ok_schema_alignment = validate_schema_alignment()

    print("\n导出 profile 校验 (generated .ics EXPORT-PROFILE):")
    ok_export_profiles = validate_export_profiles()

    print("\n安全占位符校验 (generated .ics URI/TARGET):")
    ok_security_placeholders = validate_security_placeholders()

    print("\nOUTPUT-TARGET/CHANNEL 耦合校验:")
    ok_target_channel = validate_output_target_channel_coupling()

    print("\n负例校验 (export-profile/security negative fixtures):")
    ok_negative_fixtures = validate_negative_conformance_fixtures()

    print("\n条件表达式校验 (non-time TRIGGER-CONDITION):")
    ok_conditions = validate_trigger_conditions()

    print("\n等价性校验 (after.ics 展开 == before.ics OBJECTIVE):")
    ok_equiv = verify()

    ok = (
        ok_lengths and ok_deps and ok_actions and ok_jscalendar
        and ok_jscalendar_boundaries and ok_schema_alignment and ok_export_profiles
        and ok_security_placeholders and ok_target_channel and ok_negative_fixtures
        and ok_conditions and ok_equiv
    )
    print("\n结果:", "✅ 全部校验通过" if ok else "❌ 存在校验失败")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
