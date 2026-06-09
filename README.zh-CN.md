# Floatboat iCalendar 自动化扩展

> 语言 / Languages: [English](./README.md) · **简体中文**

**Floatboat iCalendar Automation Extension** · `FB-ICAL-AUTO`

> 在标准 iCalendar (RFC 5545) 之上,用一组 `X-FLOATBOAT-*` 扩展字段,把**一个日历事件声明为一串到点自动执行的 AI Agent 任务**——同时不破坏任何通用日历客户端的显示。

`规范版本 0.12` · `状态:草案标准 (Draft Standard)` · `Profile:calendar-event-extension` · `基础:RFC 5545 / RFC 9074`

---

## 这是什么

iCalendar 只描述"何时发生什么事",不描述"到点该自动做什么"。本扩展补上后者:把日历事件变成自动化任务的可移植载体,表达调研中反复出现的统一骨架——

```
具体日期/事件  →  倒推 T−N / T+N 多阶段  →  各阶段产出物  →  推送渠道
```

普通客户端忽略全部扩展字段也能正常显示事件;只有 Floatboat 引擎会读取并执行它们。

## 仓库结构

| 路径 | 内容 |
|---|---|
| **[`SPEC.zh-CN.md`](./SPEC.zh-CN.md)** | **规范标准**(中文译本):术语、属性定义、触发/递归/展开/执行/安全等全部规范性要求。英文权威版见 [`SPEC.md`](./SPEC.md) |
| `examples/before.ics` | 原始展开版(单触发,目标内联) |
| `examples/after.ics` | 模板 DRY 重写,展开后的 objective 与 `before.ics` **逐字等价** |
| `examples/public-snapshot.ics` | 省略内部 ID、trusted-feed 控制字段与运行时状态的 public snapshot 示例 |
| `examples/multi-stage.ics` | 含阶段依赖的多阶段 `VALARM` 示例:产品发布 T−14 → T+1 |
| `examples/threshold-trigger.ics` | 使用 Level 1 条件文法的非时间 `THRESHOLD` 触发示例 |
| `examples/trend-trigger.ics` | 使用 v0.7 Level 2 条件函数的非时间 `THRESHOLD` 触发示例 |
| `examples/jscalendar-multi-stage.json` | 多阶段示例的官方 JSCalendar projection |
| `examples/schema-alignment.json` | v0.12 内部 schema 对齐与导出 profile 策略矩阵 |
| `examples/conformance-report.json` | v0.12 iCalendar / JSCalendar 导出 profile 与安全占位符正例/负例合规报告 |
| `tools/build_examples.py` | 生成示例 + 折行、依赖、阶段动作、JSCalendar、JSCalendar 导出/安全、schema 对齐、导出 profile、安全占位符、负例、条件、等价性校验 |
| `CLAUDE.md` | 本仓库的开发/避坑约定 |

> 规范性内容以 `SPEC.md`(英文权威版)为准,中文译本见 `SPEC.zh-CN.md`;本 README 仅为导览。

## 快速开始

```bash
# 重新生成 examples,并校验 after.ics 的 objective 展开后逐字相等
uv run --no-project tools/build_examples.py
```

预期输出中折行、依赖图、阶段动作、JSCalendar projection、JSCalendar 导出/安全、schema 对齐、导出 profile、安全占位符、负例、条件表达式、等价性校验均为 `[PASS]`,最终显示 `✅ 全部校验通过`。

## 设计要点

- **三层分离** — 展示层(标准 iCal)/ 自动化层(`X-FLOATBOAT-*`)/ 事实源(服务端)。`.ics` 是导出快照,不是数据库。
- **多阶段触发,双轨绑定** — 每个 T−N/T+N 阶段是一个原生 `VALARM`(客户端可见提醒),阶段元数据挂在 `VALARM` 内的 `X-*`(引擎权威)。引擎不依赖扩展字段在客户端的存活。
- **任务链依赖** — 阶段可用 `STAGE-DEPENDS-ON` 与依赖策略声明前置阶段,运行时状态仍只保存在服务端事实源。
- **非时间触发文法** — `TRIGGER-CONDITION` 为阈值、webhook、事件触发提供小型 Level 1 表达式语法。
- **Level 2 条件函数** — 可选函数覆盖尾随窗口、聚合、变化率与有界正则匹配。
- **注册阶段动作** — `STAGE-ACTION` 有稳定核心词表,也允许 `x-...` 实验扩展 token。
- **官方 JSCalendar projection** — JSON 导出将自动化元数据放入 `x-floatboat`,并与 `.ics` 阶段结构和相同的导出/安全边界做一致性校验。
- **Schema 对齐的导出 profile** — public snapshot 省略内部 ID、trusted-feed 控制字段与运行时状态;受信 Floatboat feed 可携带用于重绑和去重的不透明 ID。生成示例和内置负例都会按该策略校验。
- **可机器检查的安全目标** — `.ics` 与 JSCalendar 的 URI/target 字段必须使用服务端注入占位符,不得泄漏类似 token 的查询参数或裸 hook/webhook URL。
- **递归含非公历** — 公历用 `RRULE`;农历/节气无法原生表达,由引擎预计算为 `RDATE` 并保留 `X-*` 语义。
- **自动化三要素** — 输入(`INPUT-*`)/ 触发 / 输出(`OUTPUT-CHANNEL`)+ 失败告警(`ALERT-CHANNEL`)与可观测(`RETRY`/`DRY-RUN`/`TIMEOUT`)。
- **与 Floatboat 内部一致的执行模式** — `readonly` / `standard`;细粒度自治仍由服务端 trust policy 与 action capability 控制。
- **安全边界(硬约束)** — 密钥、Webhook 签名、PII、运行状态**绝不进 `.ics`**,一律用 `{{占位符}}`,真值在服务端;事件经客户端编辑后以 `UID` 回服务端重绑。
- **标准合法 + 向后兼容** — 仅用 RFC 5545 认可的 `x-prop`;保留 v0.1 的单触发与 `AUTOMATION-OBJECTIVE`。

## 兼容性与安全(务必先读 SPEC §11–§12)

扩展字段在"只读导入"下存活率尚可,但经 Google/Outlook 编辑或 CalDAV 中转后可靠性低。因此**事实源必须在服务端**,`.ics` 仅作快照。任何机密信息都不应写入 `.ics`。

## 路线图(详见 SPEC 附录 D)

- [ ] 反向压缩工具:展开版 → 自动抽模板、生成多阶段 `after`
- [ ] 真机兼容性实测,回填存活矩阵

## 状态

本规范为**独立草案**,尚未提交 Floatboat 官方审定;v0.12 已将字段命名与导出边界对齐到当前 Floatboat 内部 calendar/automation schema,并提供 iCalendar 与 JSCalendar 导出 profile / 安全目标的正例/负例合规证据。欢迎据此实现与反馈。
