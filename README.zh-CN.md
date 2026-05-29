# Floatboat iCalendar 自动化扩展

> 语言 / Languages: [English](./README.md) · **简体中文**

**Floatboat iCalendar Automation Extension** · `FB-ICAL-AUTO`

> 在标准 iCalendar (RFC 5545) 之上,用一组 `X-FLOATBOAT-*` 扩展字段,把**一个日历事件声明为一串到点自动执行的 AI Agent 任务**——同时不破坏任何通用日历客户端的显示。

`规范版本 0.2` · `状态:草案标准 (Draft Standard)` · `Profile:calendar-event-extension` · `基础:RFC 5545 / RFC 9074`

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
| `examples/after.ics` | 模板 DRY 等价重写,与 `before.ics` **逐字等价** |
| `examples/multi-stage.ics` | 多阶段 `VALARM` 示例:产品发布 T−14 → T+1 |
| `tools/build_examples.py` | 生成示例 + 等价性回归测试 |
| `CLAUDE.md` | 本仓库的开发/避坑约定 |

> 规范性内容以 `SPEC.md`(英文权威版)为准,中文译本见 `SPEC.zh-CN.md`;本 README 仅为导览。

## 快速开始

```bash
# 重新生成 examples,并校验 after.ics 展开后与 before.ics 逐字相等
uv run --no-project tools/build_examples.py
```

预期输出包含 `✅ 全部等价`,且无内容行超过 75 字节。

## 设计要点

- **三层分离** — 展示层(标准 iCal)/ 自动化层(`X-FLOATBOAT-*`)/ 事实源(服务端)。`.ics` 是导出快照,不是数据库。
- **多阶段触发,双轨绑定** — 每个 T−N/T+N 阶段是一个原生 `VALARM`(客户端可见提醒),阶段元数据挂在 `VALARM` 内的 `X-*`(引擎权威)。引擎不依赖扩展字段在客户端的存活。
- **递归含非公历** — 公历用 `RRULE`;农历/节气无法原生表达,由引擎预计算为 `RDATE` 并保留 `X-*` 语义。
- **自动化三要素** — 输入(`INPUT-*`)/ 触发 / 输出(`OUTPUT-CHANNEL`)+ 失败告警(`ALERT-CHANNEL`)与可观测(`RETRY`/`DRY-RUN`/`TIMEOUT`)。
- **执行模式分级** — `READONLY` / `ASSIST` / `AUTONOMOUS`,后者默认门控(须显式声明 + 重试策略)。
- **安全边界(硬约束)** — 密钥、Webhook 签名、PII、运行状态**绝不进 `.ics`**,一律用 `{{占位符}}`,真值在服务端;事件经客户端编辑后以 `UID` 回服务端重绑。
- **标准合法 + 向后兼容** — 仅用 RFC 5545 认可的 `x-prop`;保留 v0.1 的单触发与 `AUTOMATION-OBJECTIVE`。

## 兼容性与安全(务必先读 SPEC §11–§12)

扩展字段在"只读导入"下存活率尚可,但经 Google/Outlook 编辑或 CalDAV 中转后可靠性低。因此**事实源必须在服务端**,`.ics` 仅作快照。任何机密信息都不应写入 `.ics`。

## 路线图(详见 SPEC 附录 D)

- [ ] 反向压缩工具:展开版 → 自动抽模板、生成多阶段 `after`
- [ ] 真机兼容性实测,回填存活矩阵
- [ ] `TRIGGER-CONDITION` 表达式文法标准化
- [ ] 官方 JSCalendar (RFC 8984) 导出
- [ ] 与 Floatboat 内部 schema 命名对齐后定稿

## 状态

本规范为**独立草案**,尚未提交 Floatboat 官方审定,字段命名以现有 `X-FLOATBOAT-*` 私有 schema 为基础整理。欢迎据此实现与反馈。
