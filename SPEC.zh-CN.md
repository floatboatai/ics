# Floatboat iCalendar 自动化扩展规范

> 语言 / Languages: [English](./SPEC.md) · **简体中文**
>
> 英文版 `SPEC.md` 为权威规范(normative);本中文版为便利译本,如有歧义以英文为准。

**Floatboat iCalendar Automation Extension Specification**

| 项 | 值 |
|---|---|
| 文档标识 | `FB-ICAL-AUTO` |
| 规范版本 | 0.12 |
| Profile 标识 | `calendar-event-extension`(`X-FLOATBOAT-PROFILE-VERSION:12`) |
| 文档状态 | **草案标准 (Draft Standard)** —— 尚未提交 Floatboat 官方审定 |
| 发布日期 | 2026-06-08 |
| 基础标准 | RFC 5545 (iCalendar)、RFC 9074 (VALARM Extensions) |
| 需求来源 | 自动化任务调研(13 篇场景与框架文档) |
| 语言 | 中文正文 + BCP 14 英文需求关键词 |

---

## 摘要 (Abstract)

本规范在 iCalendar [RFC5545] 之上定义一组以 `X-FLOATBOAT-` 为前缀的扩展属性,以及在 `VALARM` 告警组件内承载的同前缀子属性,用于把一个标准日历事件(`VEVENT`)声明为一项或多项**由 AI Agent 在指定时机自动执行的任务**。

本规范仅使用 RFC 5545 明确允许的扩展点(`x-prop`),不引入新的顶层组件;普通日历客户端 **可(MAY)** 忽略全部扩展属性而不影响事件的正常显示。规范覆盖:可复用提示词模板与引用、基于 `VALARM` 的多阶段(T−N / T+N)触发、包含 Level 2 函数的非时间触发条件、阶段依赖图、注册阶段动作、官方 JSCalendar projection、与 Floatboat 内部 schema 及导出 profile 的对齐、重复事件(含农历/节气)的处理、输入与输出渠道声明、执行模式与可观测性、字符编码,以及安全考量。

本规范明确:`.ics` 文件是服务端事实源的**导出快照**,扩展属性 **可能(MAY)** 在经由日历客户端编辑或同步后丢失;一致性实现 **不得(MUST NOT)** 依赖扩展属性的往返完整性来保存关键状态。

---

## 目录 (Table of Contents)

1. 引言
2. 术语与约定
3. 体系结构
4. 一致性
5. 属性定义
6. 多阶段触发模型
7. 重复与递归
8. 模板与展开
9. 执行语义
10. 编码规则
11. 安全考量
12. 互操作性与客户端兼容
13. 版本与迁移
14. 参考文献
- 附录 A. 字段索引
- 附录 B. 示例
- 附录 C. 变更历史
- 附录 D. 后续工作

---

## 1. 引言 (Introduction)

### 1.1 背景与动机

iCalendar [RFC5545] 是日历数据交换的事实标准,但它只描述"何时发生什么事",不描述"到点该自动做什么"。在 AI Agent 场景下,大量任务天然由日期或事件驱动(赛事、节日、法定截止日、项目里程碑、人生大事),其共同结构为:

```
具体日期/事件  →  倒推 T−N / T+N 多个阶段  →  各阶段产出物  →  推送渠道
```

本规范为上述结构提供一套**声明式、标准合法、客户端兼容**的表示方法,使日历事件成为自动化任务的可移植载体。

### 1.2 适用范围 (Scope)

本规范定义:

- 扩展属性的语法、语义、出现位置与基数;
- 多阶段触发到 `VALARM` 的绑定方式;
- 非时间触发条件的 Level 1 表达式文法与 Level 2 函数;
- 阶段动作 token 的核心注册表;
- 面向 JSON 交换实现的官方 JSCalendar projection;
- public snapshot 与 trusted extended feed 之间的导出 profile 边界;
- 模板声明与展开算法;
- 重复事件(含非公历)的处理建议;
- 编码、安全与互操作要求。

本规范**不**定义:Agent 引擎的内部实现、任务调度算法、凭证管理机制,以及任何具体推送渠道的传输协议。这些属于实现细节,由消费方自行决定。

### 1.3 设计原则

P1. **标准合法**:仅使用 RFC 5545 允许的 `x-prop` 扩展点,不发明顶层组件。
P2. **展示无损**:通用日历客户端忽略全部扩展属性时,事件显示 **必须(MUST)** 不受影响。
P3. **职责分层**:展示、自动化元数据、事实源三层分离(见第 3 节)。
P4. **DRY**:重复的提示词以模板声明一次、按引用传参复用。
P5. **安全优先**:`.ics` 为可导出快照,**不得(MUST NOT)** 承载机密、凭证、个人身份信息或运行时状态(见第 11 节)。

---

## 2. 术语与约定 (Terminology and Conventions)

### 2.1 需求级别关键词 (Requirements Notation)

本文件中的关键词 **MUST**、**MUST NOT**、**REQUIRED**、**SHALL**、**SHALL NOT**、**SHOULD**、**SHOULD NOT**、**RECOMMENDED**、**MAY**、**OPTIONAL** 按 BCP 14 [RFC2119] [RFC8174] 解释,且仅当其以英文大写形式出现时具有规范性含义。

中文对照(仅供阅读,规范性以英文为准):MUST=必须 / MUST NOT=不得 / SHOULD=应 / SHOULD NOT=不应 / MAY=可 / RECOMMENDED=建议。

### 2.2 术语定义 (Definitions)

- **生产者 (Producer)**:生成符合本规范 `.ics` 的一方(通常为 Floatboat 服务端导出器)。
- **消费者 / 引擎 (Consumer / Engine)**:解析扩展属性并实际执行自动化任务的一方。
- **事实源 (Source of Truth)**:保存任务权威配置、凭证与运行状态的服务端存储。
- **展示层 / 自动化层 / 事实源**:见第 3.1 节的三层数据模型。
- **阶段 (Stage)**:一次自动执行单元,相对事件锚点有确定的触发偏移(T−N / T+N);在本规范中绑定到一个 `VALARM`(见第 6 节)。
- **模板 (Template)**:在日历组件级声明的、含占位符的可复用提示词文本。
- **引用 (Reference)**:在事件级或阶段级对模板的实例化引用,携带变量取值。
- **目标 (Objective)**:某阶段(或整个事件)交给 Agent 执行的自然语言任务描述,可由模板展开得到或内联给出。
- **占位符 (Placeholder)**:形如 `{{name}}`(模板变量)或 `{{VAR_NAME}}`(服务端注入变量)的标记。

### 2.3 命名空间与前缀 (Namespace and Prefix)

- 本规范定义的全部扩展属性 **MUST** 以 `X-FLOATBOAT-` 为前缀。
- 阶段级子属性 **MUST** 仅出现在 `VEVENT` 内的 `VALARM` 组件中(见第 6 节)。
- 生产者 **MUST NOT** 使用本前缀承载未在本规范或其后续版本中定义的语义,除非以 `X-FLOATBOAT-X-` 二级前缀标注为厂商私有试验字段。
- 消费者遇到无法识别的 `X-FLOATBOAT-*` 属性时 **SHOULD** 忽略之并继续处理(向前兼容)。

### 2.4 引用的基础组件

本规范复用下列 iCalendar 标准元素,其语法与语义以基础标准为准:`VCALENDAR`、`VEVENT`、`VALARM`、`UID`、`DTSTART`、`DTEND`、`SUMMARY`、`DESCRIPTION`、`LOCATION`、`RRULE`、`RDATE`、`EXDATE`、`TRIGGER`、`ACTION`、`RELATED-TO`。

---

## 3. 体系结构 (Architecture)

### 3.1 三层数据模型

符合本规范的部署 **MUST** 在概念上区分以下三层:

| 层 | 载体 | 读者 | 持久性 |
|---|---|---|---|
| 展示层 (Presentation) | 标准 iCal 属性:`SUMMARY` / `DTSTART` / `DESCRIPTION` / `VALARM` | 人与日历客户端 | 权威,**MUST** 保持完整 |
| 自动化层 (Automation) | `X-FLOATBOAT-*` 属性(事件级与告警级) | 消费者/引擎 | 非权威,**MAY** 被客户端剥离 |
| 事实源 (Source of Truth) | 服务端存储:凭证、运行状态、历史 | 引擎 | 唯一权威 |

规范性约束:

- 生产者 **MUST** 保证:即便自动化层被完全移除,展示层仍构成一个合法且语义完整的 iCalendar 对象。
- 消费者 **MUST NOT** 将"不可丢失"的状态(如执行历史、凭证、上次运行时间)仅保存在自动化层;此类数据 **MUST** 以事实源为准。
- 当经客户端编辑/同步回流的 `.ics` 缺失自动化层时,消费者 **SHOULD** 以事件 `UID` 为锚,从事实源重新绑定任务配置(见第 13 节)。

### 3.2 自动化任务统一模型

一个自动化事件 **MAY** 由下述要素构成;其中"明确触发"与"可推送输出"为可执行任务的必要条件:

1. **结构化输入 (Input)** —— `X-FLOATBOAT-INPUT-SOURCE` / `-INPUT-URI`(第 5.2.5 节)。
2. **明确触发 (Trigger)** —— 时间触发以多阶段 `VALARM` 表达(第 6 节);非时间触发以 `X-FLOATBOAT-TRIGGER-TYPE` / `-TRIGGER-CONDITION` 表达;重复以 `RRULE` 与 `X-FLOATBOAT-RECUR-TYPE` 表达(第 7 节)。
3. **可推送输出 (Output)** —— `X-FLOATBOAT-OUTPUT-CHANNEL` / `-OUTPUT-TARGET`,失败告警另由 `-ALERT-CHANNEL` 表达(第 5.2.5 节)。
4. **可选任务链 (Task chain)** —— 阶段级依赖由 `X-FLOATBOAT-STAGE-DEPENDS-ON` 与 `X-FLOATBOAT-DEPENDENCY-POLICY` 声明(第 5.3、6.4 节)。

---

## 4. 一致性 (Conformance)

### 4.1 生产者一致性 (Conforming Producer)

一个一致性生产者 **MUST**:

- 输出合法的 RFC 5545 文档,且满足 P2(展示无损);
- 在 `VCALENDAR` 上声明 `X-FLOATBOAT-EXPORT-SCHEMA` 与 `X-FLOATBOAT-PROFILE-VERSION`;
- 对所有 `X-FLOATBOAT-*` 属性遵守本规范的语法、基数与编码要求(第 5、10 节);
- 不在任何 `X-FLOATBOAT-*` 属性中写入第 11 节列出的禁放内容;
- 对任何作为可执行自动化任务导出的 `VEVENT`,同时输出明确触发与至少一个可推送输出渠道(第 3.2 节)。明确触发为:`VALARM` 阶段(第 6 节)、带 `-TRIGGER-CONDITION` 的非时间 `X-FLOATBOAT-TRIGGER-TYPE`(第 5.2.4 节),或 legacy 单触发(第 5.2.4 节);推送渠道为 `X-FLOATBOAT-OUTPUT-CHANNEL`。缺少其中任一项的 `VEVENT` 为仅展示或不可执行事件,不受本要求约束。

### 4.2 消费者一致性 (Conforming Consumer)

一个一致性消费者 **MUST**:

- 正确解析行折叠、字符转义与属性特定结构化解析(第 10 节)后再解释属性值;
- 实现第 8.2 节的模板展开算法;
- 遵守第 9 节的执行模式语义,尤其是 `standard` 模式本身不授予副作用权限这一规则;
- 忽略其无法识别的 `X-FLOATBOAT-*` 属性而不中止处理(第 4.3 节)。

### 4.3 扩展性与未知字段

本规范的属性集合 **MAY** 在后续版本中扩充。消费者 **MUST** 对未知 `X-FLOATBOAT-*` 属性采取忽略策略;生产者 **MUST NOT** 假设消费者能识别高于其 `PROFILE-VERSION` 的字段。

---

## 5. 属性定义 (Property Definitions)

本节为规范主体。每个属性给出:出现位置与基数、值、规则、示例。除非另有说明,所有文本值遵守第 10 节的转义与折行。

### 5.1 日历组件级属性 (Calendar Component)

置于 `VCALENDAR` 内、`VEVENT` 之外。

**`X-FLOATBOAT-EXPORT-SCHEMA`**
- 位置/基数:`VCALENDAR`,**1**(一致性生产者必备)。
- 值:固定字符串 `calendar-event-extension`。
- 规则:标识该日历采用本规范定义的 profile。

**`X-FLOATBOAT-PROFILE-VERSION`**
- 位置/基数:`VCALENDAR`,**1**。
- 值:正整数。本规范对应值为 `12`。
- 规则:消费者 **MUST** 据此判定可用字段集;遇到更高版本时 **SHOULD** 按 4.3 节降级处理。

**`X-FLOATBOAT-EXPORT-PROFILE`**
- 位置/基数:`VCALENDAR`,**0..1**;profile-version 12 生产者 **SHOULD** 输出。
- 值:`public-snapshot` | `trusted-extended-feed`。
- 规则:声明使用了第 5.2.1 节中的哪个导出 profile。若省略,消费者 **MUST** 将文件视为未知 profile snapshot,且 **MUST NOT** 仅因出现不透明身份字段就假定其拥有 trusted-feed 权限。

**`X-FLOATBOAT-PROMPT-TEMPLATE`**
- 位置/基数:`VCALENDAR`,**0..n**(以 `ID` 区分)。
- 参数:`ID`(**REQUIRED**,模板唯一标识,建议 kebab-case)、`VERSION`(**RECOMMENDED**,正整数)、`LANG`(**OPTIONAL**,BCP 47 [RFC5646] 语言标签)。
- 值:提示词正文,**MAY** 含 `{{name}}` 形式占位符;变量名建议 snake_case。
- 规则:同一 `ID` 的多个版本 **MAY** 并存,以 `VERSION` 区分。每个 `(ID, VERSION)` 组合 **MUST** 唯一对应一份模板正文;生产者 **MUST NOT** 输出两条 `(ID, VERSION)` 相同的 `PROMPT-TEMPLATE`。`LANG` 仅为展示/标注元数据,**不是**选择键;同一提示词的多语言变体 **MUST** 使用不同的模板 `ID`(`OBJECTIVE-REF` 中没有语言选择器)。模板由第 8 节的引用与展开机制消费。
- 说明(参考性):`ID`、`VERSION`、`LANG` 为本 profile 定义的属性参数,并非向 IANA 注册的参数。按 RFC 5545 §3.2,厂商自定义参数通常加 `X-` 前缀,因此严格的 RFC 5545 校验器 **MAY** 标记这些无前缀名称,这属预期行为。符合本规范的消费者依据其 profile 定义识别它们;为保持稳定与向后兼容,这些名称保留为无前缀形式。

### 5.2 事件组件级属性 (Event Component)

置于 `VEVENT` 内。

#### 5.2.1 身份与上下文属性

下列属性用于把 `.ics` 自动化层与 Floatboat 内部 `CalendarEvent` / `AutomationProfile` 标识对齐。它们是不透明标识,不是面向用户展示的标签。各属性基数均为 `VEVENT` **0..1**。

| 属性 | 内部对应字段 | 导出策略 |
|---|---|---|
| `X-FLOATBOAT-PROVIDER-KIND` | `CalendarEvent.providerKind` | **MAY** 出现在 public snapshot 与 trusted feed。已知值包括 `floatboat_calendar`、`system_calendar`、`google_calendar`、`microsoft_calendar`、`caldav`、`lark_calendar`、`notion_calendar`、`floatboat_ics_subscription`、`external_ics_subscription`。 |
| `X-FLOATBOAT-EVENT-ID` | `CalendarEvent.id` | trusted feed **MAY** 输出;用户可下载的 public snapshot **SHOULD NOT** 输出。 |
| `X-FLOATBOAT-BINDING-ID` | `AutomationProfile.bindingId` | trusted feed **MAY** 输出;用户可下载的 public snapshot **SHOULD NOT** 输出。 |
| `X-FLOATBOAT-TASK-ID` | `AutomationProfile.taskId` / `TaskTemplate.taskId` | trusted feed **MAY** 输出;用户可下载的 public snapshot **SHOULD NOT** 输出。 |
| `X-FLOATBOAT-WORKSPACE-ID` | `AutomationProfile.workspaceId` | trusted feed **MAY** 输出;public snapshot **MUST NOT** 输出,除非用户明确选择导出租户上下文。 |
| `X-FLOATBOAT-WORKSPACE-NAME` | `AutomationProfile.workspaceName` | trusted feed **MAY** 输出;public snapshot **MUST NOT** 输出,除非用户明确选择导出租户上下文。 |

导出 profile:

- **Public snapshot**:用户可下载或可分享的 `.ics`。它保留普通日历展示与安全的声明式自动化字段,但省略内部 ID、工作区上下文和运行时状态。
- **Trusted extended feed**:Floatboat 控制的 feed 或明确受信的合作方通道。它 **MAY** 携带用于去重、重绑和订阅导入的不透明标识。

一致性消费者 **MUST NOT** 要求身份/上下文字段存在才执行 public snapshot。当身份字段缺失时,消费者 **SHOULD** 使用 `UID` 加服务端事实源进行重绑。

#### 5.2.2 核心控制属性

**`X-FLOATBOAT-EXECUTION-MODE`**
- 位置/基数:`VEVENT` **0..1**;**MAY** 在 `VALARM` 内出现以覆盖单阶段。
- 值:`readonly` | `standard`(语义见第 9.1 节)。
- 规则:省略时消费者 **MUST** 取 `readonly`。这些 token 与 Floatboat 内部 `AutomationTaskExecutionMode` 对齐。细粒度自治能力由事实源中的 trust policy 与 action capabilities 控制,不由 `.ics` 单独授予。
- legacy 兼容:消费者 **SHOULD** 接受 `READONLY` 并视为 `readonly`,接受 `ASSIST` 或 `AUTONOMOUS` 并视为 `standard`;面向 profile version 8 或更高版本的生产者在输出该属性时 **MUST** 使用小写规范 token。
- 示例:`X-FLOATBOAT-EXECUTION-MODE:standard`

**`X-FLOATBOAT-AUTOMATION-STATUS`**
- 位置/基数:`VEVENT` **0..1**。
- 值:`active` | `paused` | `archived`。
- 规则:省略时消费者 **MUST** 取 `active`。值非 `active` 时,消费者 **MUST NOT** 触发任何阶段。

**`X-FLOATBOAT-URGENCY`**
- 位置/基数:`VEVENT` **0..1**。
- 值:`hard` | `soft`。
- 规则:省略时取 `soft`。`hard` 表示错过具有不可逆后果(如法定罚款);消费者 **SHOULD** 对 `hard` 事件强制配置 `RETRY-POLICY` 与 `ALERT-CHANNEL`。

#### 5.2.3 目标声明

**`X-FLOATBOAT-OBJECTIVE-REF`**
- 位置/基数:`VEVENT` **0..1**;**MAY** 在 `VALARM` 内出现(阶段目标,见 5.3)。
- 参数:`TEMPLATE`(**REQUIRED**,被引用模板的 `ID`)、`VERSION`(**OPTIONAL**,期望模板版本)。
- 值:`key1=value1,key2=value2` 形式的变量赋值(编码见第 10.3 节)。
- 规则:若声明了 `VERSION` 且与现存模板不符,消费者 **MUST** 选择拒绝执行、降级或告警之一并 **SHOULD** 记录。展开见第 8.2 节。

**`X-FLOATBOAT-AUTOMATION-OBJECTIVE`**(legacy)
- 位置/基数:`VEVENT` **0..1**。
- 值:已完全展开的目标文本。
- 规则:为兼容 v0.1 保留。当同一组件内同时存在 `OBJECTIVE-REF` 与本属性时,消费者 **MUST** 以 `OBJECTIVE-REF` 为准,本属性视为派生缓存。新生产者 **SHOULD** 改用 `OBJECTIVE-REF`。

#### 5.2.4 触发属性

时间触发 **MUST** 以第 6 节的多阶段 `VALARM` 表达。下列属性用于**非时间**触发:

**`X-FLOATBOAT-TRIGGER-TYPE`**
- 位置/基数:`VEVENT` **0..1**。值:`TIME`(默认) | `THRESHOLD` | `WEBHOOK` | `EVENT`。
- 规则:省略时取 `TIME`。

**`X-FLOATBOAT-TRIGGER-CONDITION`**
- 位置/基数:`VEVENT` **0..1**。值:Level 1 或 Level 2 条件表达式(第 6.5、6.6 节),如 `pm25 > 75 AND city == "Beijing"` 或 `AVG(pm25, PT1H) > 75`。
- 规则:当 `TRIGGER-TYPE` 非 `TIME` 时 **REQUIRED**;表达式所引用的数据来源 **MUST** 经 `INPUT-*` 声明。一致性生产者 **MUST** 输出与其声明 profile version 匹配的合法条件。消费者 **MUST NOT** 触发缺失、非法或无法求值的非时间触发。

**legacy 单触发**:`X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR`(`start` | `end`)、`X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS`(整数秒,负值表示锚点之前)与 `X-FLOATBOAT-AUTOMATION-TRIGGER-AT`(Unix epoch 毫秒整数,表示 UTC 绝对触发瞬时)。这些字段为单阶段兼容表示;若存在 `TRIGGER-AT`,消费者 **MUST** 将任务解释为绝对时间单阶段触发;否则 **MUST** 将 `ANCHOR` + `OFFSET-SECONDS` 等价解释为一个 `TRIGGER;RELATED=<anchor>` 偏移的单阶段(见第 6 节)。新生产者 **SHOULD** 使用 `VALARM` 阶段表达时间触发。

#### 5.2.5 输入 / 输出 / 可观测属性

均位于 `VEVENT`,基数 **0..1**;`OUTPUT-CHANNEL`、`EXECUTION-MODE` 等 **MAY** 在 `VALARM` 内被阶段覆盖。

| 属性 | 值 / 示例 | 规则 |
|---|---|---|
| `X-FLOATBOAT-INPUT-SOURCE` | `RSS`/`API`/`WEBHOOK`/`EMAIL`/`FORM`/`SENSOR`/`FILE`/`NONE` | 输入入口类别 |
| `X-FLOATBOAT-INPUT-URI` | `https://rsshub.app/.../{{USER_ID}}` | **MUST** 为占位符形式;**MUST NOT** 含密钥/签名(第 11 节) |
| `X-FLOATBOAT-OUTPUT-CHANNEL` | `FEISHU,BARK,NOTION` | 结构化 token 列表(第 10.4 节),至少一项渠道 |
| `X-FLOATBOAT-OUTPUT-TARGET` | `feishu://chat/{{CHAT_ID}}` | **OPTIONAL**,为**主**(首个)`OUTPUT-CHANNEL` token 的占位符形式提示;存在时 **MUST** 为占位符形式。其余渠道(以及 `ALERT-CHANNEL`)的目标由事实源按渠道 token 逐一解析;消费者 **MUST NOT** 假设单个 `OUTPUT-TARGET` 适用于列表中的每个渠道 |
| `X-FLOATBOAT-ALERT-CHANNEL` | `BARK` | 失败告警专用渠道;**SHOULD** 与业务输出渠道分离 |
| `X-FLOATBOAT-RETRY-POLICY` | `MAX=3;INTERVAL=5m;BACKOFF=exponential` | 结构化重试策略;值内 `;` **MUST** 按 10.1 转义为 `\;` |
| `X-FLOATBOAT-TIMEOUT` | `PT10M` | 单次执行超时,ISO 8601 Duration |
| `X-FLOATBOAT-DRY-RUN` | `TRUE` / `FALSE` | 演练模式;新授权的 `standard` 自动化首次上线 **SHOULD** 为 `TRUE`,除非事实源策略已批准真实执行 |
| `X-FLOATBOAT-ROLLBACK-HINT` | `NOTIFY_HUMAN` / `NOOP` / 自由文本 | 失败后的恢复指引 |

#### 5.2.6 重复属性

| 属性 | 值 | 规则 |
|---|---|---|
| `X-FLOATBOAT-RECUR-TYPE` | `GREGORIAN`/`LUNAR`/`JIEQI`/`WORKDAY_ADJUSTED`/`ONCE` | 重复语义类别;落地见第 7 节 |
| `X-FLOATBOAT-LUNAR-RULE` | `MONTH=7;DAY=15;LEAP=false` | 农历规则;`;` **MUST** 转义 |
| `X-FLOATBOAT-JIEQI` | `QINGMING`/`DONGZHI`/… | 节气标识 |
| `X-FLOATBOAT-RESCHEDULE-RULE` | `NEXT_WORKDAY`/`PREV_WORKDAY`/`NONE` | 落入非工作日时的顺延策略 |

### 5.3 告警组件级属性(阶段)

承载下列属性的 `VALARM` 称为一个 **Floatboat 阶段 (Stage)**。除本规范属性外,该 `VALARM` **MUST** 同时满足 RFC 5545 对 `VALARM` 的要求(至少含 `ACTION` 与 `TRIGGER`);其语义见第 6 节。

**`X-FLOATBOAT-STAGE-ID`**
- 位置/基数:`VALARM` **1**(凡 Floatboat 阶段必备)。
- 值:在所属 `VEVENT` 内唯一的稳定标识,如 `t-14`、`t+1`。
- 规则:消费者 **MUST** 以此识别阶段身份(用于幂等、重试与去重),且 **MUST NOT** 依赖阶段在文件中的相对顺序作为身份。

**`X-FLOATBOAT-STAGE-ACTION`**
- 位置/基数:`VALARM` **0..1**。
- 值:注册阶段动作 token(第 9.3 节),或匹配 `x-[a-z0-9][a-z0-9_-]*` 的实验 token。
- 规则:供消费者选择产出形态。面向 profile version 5 或更高版本的生产者 **MUST** 使用核心注册 token 或实验 `x-...` token。消费者若不识别某个合法 token,**SHOULD** 按通用任务处理并 **SHOULD** 记录动作降级。

**`X-FLOATBOAT-STAGE-DEPENDS-ON`**
- 位置/基数:`VALARM` **0..1**。
- 值:同一 `VEVENT` 内 `X-FLOATBOAT-STAGE-ID` 的结构化 token 列表(第 10.4 节),如 `t-14,t-3`。
- 规则:声明前置阶段。生产者 **MUST** 保证每个被引用阶段都存在于同一事件中,且依赖图无环。消费者 **MUST** 在执行前检测缺失引用与环,并 **MUST NOT** 触发无效的依赖阶段。

**`X-FLOATBOAT-DEPENDENCY-POLICY`**
- 位置/基数:`VALARM` **0..1**。
- 值:`ALL_SUCCEEDED` | `ALL_FINISHED` | `ANY_SUCCEEDED`。
- 规则:仅在存在 `X-FLOATBOAT-STAGE-DEPENDS-ON` 时生效。省略时消费者 **MUST** 取 `ALL_SUCCEEDED`。策略语义见第 6.4 节。

**阶段目标**:每个阶段 **MUST** 恰好提供 `X-FLOATBOAT-OBJECTIVE-REF`(语法同 5.2.3)或 `X-FLOATBOAT-OBJECTIVE`(内联文本)之一。

**阶段级覆盖**:`X-FLOATBOAT-OUTPUT-CHANNEL`、`X-FLOATBOAT-OUTPUT-TARGET`、`X-FLOATBOAT-EXECUTION-MODE` **MAY** 出现在 `VALARM` 内,覆盖同名事件级属性,仅对该阶段生效。由于 `X-FLOATBOAT-OUTPUT-TARGET` 仅是主渠道的 OPTIONAL 提示(第 5.2.5 节),若某阶段覆盖了 `X-FLOATBOAT-OUTPUT-CHANNEL` 而未同时覆盖 `X-FLOATBOAT-OUTPUT-TARGET`,该阶段**不会**把事件级 target 作为其新主渠道的字面目标继承;消费者 **MUST** 按渠道 token 从事实源解析该阶段的逐渠道目标。

---

## 6. 多阶段触发模型 (Multi-Stage Triggering)

### 6.1 双轨绑定(规范性)

时间驱动的自动化以"阶段"为单位。一致性实现 **MUST** 遵循双轨绑定:

- **轨道 A(对人 / 客户端可见)**:每个阶段 **MUST** 表示为一个 `VALARM`,含 `ACTION:DISPLAY` 与 `TRIGGER`,且 **SHOULD** 含人类可读的 `DESCRIPTION`。这使通用客户端能显示提醒。
- **轨道 B(对引擎权威)**:阶段的机器可读元数据以 `VALARM` 内的 `X-FLOATBOAT-*` 子属性承载,消费者 **MUST** 以其为权威。

消费者 **MUST NOT** 依赖 `VALARM` 或其子属性在第三方客户端往返后的存活;事实源 **MUST** 保有完整的阶段清单(第 3.1 节),`.ics` 中的阶段视为其导出投影。

### 6.2 偏移与锚点

- 阶段触发时机 **MUST** 由 `VALARM` 的 `TRIGGER` 表达。相对触发 **MUST** 使用 `RELATED=START` 或 `RELATED=END` 参数与一个 ISO 8601 Duration 值。
- 负值表示锚点**之前**(T−N),正值表示锚点**之后**(T+N)。例:`TRIGGER;RELATED=START:-P14D`(开始前 14 天)、`TRIGGER;RELATED=START:P1D`(开始后 1 天)、`TRIGGER;RELATED=START:PT0S`(锚点当刻)。
- 绝对触发 **MAY** 使用 `VALUE=DATE-TIME` 形式的 `TRIGGER`。

### 6.3 阶段标识与链接

- 每个阶段 `VALARM` **SHOULD** 携带 `UID`(RFC 9074),以支持跨同步的稳定引用与确认(`ACKNOWLEDGED`)。
- 阶段的执行顺序主要由各自 `TRIGGER` 的解析时刻决定;第 6.4 节增加可选依赖图,用于进一步约束可执行性。

### 6.4 阶段依赖图 (Stage Dependencies)

一个阶段 **MAY** 依赖同一 `VEVENT` 中的一个或多个其它阶段。依赖约束执行资格;依赖不替代 `TRIGGER`。

规范性规则:

- 消费者 **MUST NOT** 在下列两个条件同时满足前触发依赖阶段:其 `TRIGGER` 时刻已到达,且其 `X-FLOATBOAT-DEPENDENCY-POLICY` 已满足。
- 若全部依赖早于该阶段触发时刻满足,消费者 **MUST** 等到触发时刻。
- 若触发时刻已到而依赖尚未满足,消费者 **SHOULD** 等待依赖收敛,但受超时与重试策略约束。
- 依赖运行时状态(成功、失败、跳过、结果引用) **MUST** 存在事实源中,不得写入 `.ics` 导出。
- 消费者 **SHOULD** 将依赖状态与结果引用注入下游任务上下文,但本规范不定义结果载荷传输格式。

策略语义:

| 策略 | 阶段获得执行资格的条件 |
|---|---|
| `ALL_SUCCEEDED` | 每个依赖阶段都以成功作为终态 |
| `ALL_FINISHED` | 每个依赖阶段都到达终态(`success`、`failure` 或 `skipped`) |
| `ANY_SUCCEEDED` | 至少一个依赖阶段以成功作为终态;若全部结束且无成功,该阶段被阻塞 |

若依赖策略无法满足,消费者 **MUST NOT** 执行该依赖阶段,并 **SHOULD** 通过 `X-FLOATBOAT-ALERT-CHANNEL` 触发告警。

### 6.5 非时间触发条件 (Non-Time Trigger Conditions)

当 `X-FLOATBOAT-TRIGGER-TYPE` 为 `THRESHOLD`、`WEBHOOK` 或 `EVENT` 时,事件 **MUST** 携带 `X-FLOATBOAT-TRIGGER-CONDITION`。v0.4 定义如下 **Level 1** 条件文法。它有意保持很小,使生产者与消费者无需嵌入通用脚本语言也能互操作。

```ebnf
condition      = or_expr ;
or_expr        = and_expr , { "OR" , and_expr } ;
and_expr       = primary , { "AND" , primary } ;
primary        = comparison | existence | "(" , condition , ")" ;
comparison     = path , operator , literal ;
existence      = "EXISTS" , path ;
operator       = "==" | "!=" | ">=" | "<=" | ">" | "<" | "CONTAINS" ;
path           = identifier , { "." , identifier } ;
identifier     = ( ALPHA | "_" ) , { ALPHA | DIGIT | "_" | "-" } ;
literal        = number | boolean | quoted_string ;
number         = [ "-" ] , DIGIT , { DIGIT } , [ "." , DIGIT , { DIGIT } ] ;
boolean        = "true" | "false" ;
quoted_string  = DQUOTE , { escaped_char | non_quote_char } , DQUOTE ;
```

本语法中的 `ALPHA` 与 `DIGIT` 指 ASCII 字母与数字。在 `quoted_string` 内,`\"` 表示字面引号,`\\` 表示 iCalendar TEXT 解除转义后的字面反斜杠。

词法规则(同时适用于上文 Level 1 文法与第 6.6 节 Level 2 文法):条件值按从左到右逐位置取最长匹配 token 进行分词。token 之间的 SPACE(U+0020)与 TAB(U+0009)为 **OPTIONAL** 且不具语义;`pm25>75` 与 `pm25 > 75`、`AVG(pm25,PT1H)` 与 `AVG(pm25, PT1H)` 等价。`quoted_string` 内的空白具有语义,按原文逐字保留。两个本会合并为单一 token 的相邻 token——例如两个 `identifier`,或 `identifier` 紧跟 `AND` 之类关键词——**MUST** 以空白或分隔符(运算符、`,` 或括号)分隔;除此之外不要求其它 token 间分隔。

规范性规则:

- 运算符与关键词(`AND`、`OR`、`EXISTS`、`CONTAINS`)区分大小写,**MUST** 按上文原样书写。
- 标识符 **MUST NOT** 使用任何保留字:`AND`、`OR`、`EXISTS`、`CONTAINS`、`true` 或 `false`。
- 括号 **MAY** 用于分组。运算优先级为:括号、比较/存在判断、`AND`、`OR`。
- `path` 命名 `INPUT-*` 所标识结构化输入载荷中的字段;嵌套字段用点号访问。
- 数值比较运算符(`>`、`<`、`>=`、`<=`) **MUST** 仅用于数值。若 path 缺失或值类型与运算符不兼容,该谓词求值为 false,消费者 **SHOULD** 记录类型不匹配。
- 等值运算符(`==`、`!=`)不做隐式跨类型转换。`CONTAINS` 适用于字符串或列表型值;若解析出的类型不支持该运算,求值为 false。本文法不提供通用 `NOT` 运算符:除 `!=` 不等运算符外的取反在本版本中有意不予支持,生产者 **MUST NOT** 依赖任何取反关键词被识别。
- 生产者 **MUST NOT** 在 `TRIGGER-CONDITION` 中放入机密、签名 URL、PII 或原始 webhook 载荷;表达式命名字段,而不承载敏感值。
- 消费者 **MUST** 将条件语言视为数据,而非可执行代码,并 **MUST NOT** 将其传给 shell、SQL 引擎、JavaScript 求值器或其它通用执行引擎。

示例:

| 触发类型 | 条件 |
|---|---|
| `THRESHOLD` | `pm25 > 75 AND city == "Beijing"` |
| `WEBHOOK` | `event.type == "release.published" AND repository == "floatboat"` |
| `EVENT` | `EXISTS payload.order_id AND payload.status == "paid"` |

### 6.6 Level 2 条件函数 (Level 2 Condition Functions)

v0.7 在 Level 1 条件之上增加一组小型固定函数。函数仍是声明式表达式,不是脚本钩子。

Level 2 对文法扩展如下:

```ebnf
primary        = comparison | existence | boolean_function | "(" , condition , ")" ;
comparison     = value_expr , operator , literal ;
value_expr     = path | window_function ;
window_function = function_name , "(" , path , "," , duration , ")" ;
boolean_function = "MATCHES" , "(" , path , "," , quoted_string , ")" ;
function_name  = "AVG" | "MIN" | "MAX" | "SUM" | "COUNT" | "DELTA" | "RATE" ;
duration       = ISO8601-DURATION ;
```

函数语义:

| 函数 | 结果 |
|---|---|
| `AVG(path, duration)` | 尾随窗口内数值样本的算术平均值 |
| `MIN(path, duration)` | 尾随窗口内数值样本的最小值 |
| `MAX(path, duration)` | 尾随窗口内数值样本的最大值 |
| `SUM(path, duration)` | 尾随窗口内数值样本求和 |
| `COUNT(path, duration)` | 尾随窗口内样本数量 |
| `DELTA(path, duration)` | 尾随窗口内最新数值减最早数值 |
| `RATE(path, duration)` | `DELTA(path, duration)` 除以窗口小时数 |
| `MATCHES(path, quoted_string)` | 对字符串值应用正则表达式后的布尔结果 |

规范性规则:

- 函数名区分大小写,**MUST** 按注册名原样书写。
- 在 Level 2,函数名 `AVG`、`MIN`、`MAX`、`SUM`、`COUNT`、`DELTA`、`RATE`、`MATCHES` 为保留字,**MUST NOT** 用作 `path` 标识符,作为 6.5 节保留字集合的扩展。
- 窗口函数作用于所声明 `INPUT-*` 数据源提供的数据。若实现没有请求窗口内的样本历史,谓词 **MUST** 求值为 false,并 **SHOULD** 记录缺失历史。
- `duration` **MUST** 是 ISO 8601 duration token,如 `PT30M`、`PT1H` 或 `P1D`;**MUST NOT** 为零或负数。
- `AVG`、`MIN`、`MAX`、`SUM`、`COUNT`、`DELTA`、`RATE` **MUST** 仅用于比较表达式。`MATCHES` 是布尔 primary 表达式。
- `MATCHES` **MUST** 使用实现安全、运行时间有界的正则引擎;若 pattern 非法或超过实现限制,谓词求值为 false,并且对 `hard` 紧急度事件 **SHOULD** 触发告警。
- 仅支持 Level 1 的消费者 **MUST NOT** 执行包含 Level 2 函数的非时间触发;并 **SHOULD** 报告不支持的条件级别。

示例:

```text
AVG(pm25, PT1H) > 75 AND DELTA(pm25, PT30M) > 10 AND MATCHES(city, "^Bei")
```

---

## 7. 重复与递归 (Recurrence)

### 7.1 公历重复

公历周期 **MUST** 使用原生 `RRULE` / `RDATE` / `EXDATE` 表达,并 **SHOULD** 置 `X-FLOATBOAT-RECUR-TYPE:GREGORIAN`。

### 7.2 农历与节气

iCalendar 无农历/节气概念。对农历或节气重复:

- 生产者 **MUST** 将其在一个有界时间范围内**预计算**为具体公历日期,并以 `RDATE;VALUE=DATE:…` 落地,使所有客户端可显示;
- 生产者 **SHOULD** 保留 `X-FLOATBOAT-LUNAR-RULE` 或 `X-FLOATBOAT-JIEQI` 以便后续重新展开;
- 生产者 **MAY** 附带 RFC 7529 的 `RSCALE` 作为语义注解,但 **MUST NOT** 依赖客户端据其展开(支持率极低)。

### 7.3 工作日顺延

`RRULE` 无节假日感知。对"遇非工作日顺延"的事件,生产者 **MUST** 在预计算后以 `RDATE`/`EXDATE` 落地确定日期,或由消费者在触发时按 `X-FLOATBOAT-RESCHEDULE-RULE` 计算。

### 7.4 重算责任

对 `LUNAR` / `JIEQI` / `WORKDAY_ADJUSTED` 类事件,生产者 **SHOULD** 周期性重新展开并重新导出 `.ics`,以延续预计算窗口。该重算属于服务端职责,日历客户端不承担。

---

## 8. 模板与展开 (Templating and Expansion)

### 8.1 声明与引用

模板在日历组件级由 `X-FLOATBOAT-PROMPT-TEMPLATE` 声明(第 5.1 节),在事件级或阶段级由 `X-FLOATBOAT-OBJECTIVE-REF` 引用(第 5.2.3 节)。模板机制为**纯字符串替换**,**MUST NOT** 包含条件、循环或宏。

### 8.2 展开算法(规范性)

消费者 **MUST** 在触发任务之前按下列步骤得到最终目标文本:

1. 按 RFC 5545 解析 `VCALENDAR`:先解除行折叠(第 10.2 节),再对 TEXT 值解除转义(第 10.1 节)。
2. 收集所有 `X-FLOATBOAT-PROMPT-TEMPLATE`,按 `(ID, VERSION)` 建立索引,记录其正文(`LANG` 仅作标注)。若两条模板的 `(ID, VERSION)` 相同,消费者 **MUST** 视该索引为歧义并报错;**MUST NOT** 用 `LANG` 消歧。
3. 对每个目标承载点(事件级目标,以及每个阶段 `VALARM`):
   a. 若存在 `X-FLOATBOAT-OBJECTIVE-REF`:
      i. 取其 `TEMPLATE` 对应模板正文;若声明了 `VERSION` 且与索引不符,按 5.2.3 规则处理。
      ii. 将引用值解析为有序的 `key=value` 对(以未转义的 `,` 分隔,再以首个 `=` 分键值),并按第 10.3 节解码。
      iii. 对模板正文中每个 `{{key}}` 占位符,以对应 value 做全局字面替换。
   b. 否则若存在内联目标(阶段 `X-FLOATBOAT-OBJECTIVE` 或事件 `X-FLOATBOAT-AUTOMATION-OBJECTIVE`):原样采用。
   c. 否则:该承载点无目标,消费者 **MUST** 视其为无任务(跳过或按策略报错)。
4. 展开后若仍残留未解析的 `{{…}}` 占位符,消费者 **MUST** 将其报告为错误,且 **SHOULD NOT** 在占位符未解析的情况下执行任务。
5. 将最终目标连同触发偏移、输入、输出渠道与执行模式注入任务上下文。

### 8.3 版本匹配

引用 **MAY** 通过 `VERSION` 锁定模板版本。生产者修改模板语义时 **SHOULD** 递增 `VERSION`;变更占位符名称属于破坏性变更,**SHOULD** 新建模板 `ID` 而非原地改名(见第 13 节)。

---

## 9. 执行语义 (Execution Semantics)

### 9.1 执行模式

| 模式 | 语义 | 副作用 |
|---|---|---|
| `readonly` | 仅读取数据、生成报告/摘要,直接执行 | 无写副作用 |
| `standard` | 可准备草稿,或执行事实源 trust policy 允许的动作 | 仅限 `.ics` 快照之外已明确授权的动作 |

门控要求:

- 省略 `EXECUTION-MODE` 时,消费者 **MUST** 以 `readonly` 执行。
- `standard` 不是能力授权。消费者在执行任何有副作用操作前 **MUST** 检查事实源中的 trust policy 与 action capability 集合。
- 一致性 v0.12 生产者在输出该属性时 **MUST** 使用小写 `readonly` 或 `standard`;依 12.3 节,`public-snapshot` 生产者将其整体省略,消费者则默认 `readonly`。消费者 **SHOULD** 按 5.2.2 节接受 legacy `READONLY`、`ASSIST`、`AUTONOMOUS` token。
- 阶段级 `EXECUTION-MODE` 覆盖事件级,且仅对该阶段生效。

### 9.2 可观测与可恢复

- 消费者 **SHOULD** 通过 `X-FLOATBOAT-ALERT-CHANNEL` 发送失败告警,且该渠道 **SHOULD** 独立于业务输出渠道,以避免主渠道故障导致的静默失败。
- 消费者 **SHOULD** 遵守 `X-FLOATBOAT-RETRY-POLICY` 与 `X-FLOATBOAT-TIMEOUT`;超出重试上限后 **MUST** 触发告警而非静默放弃。
- 当 `X-FLOATBOAT-DRY-RUN:TRUE` 时,消费者 **MUST NOT** 产生任何外部可见副作用,仅产出演练结果。

### 9.3 阶段动作注册表 (Stage Action Registry)

`X-FLOATBOAT-STAGE-ACTION` 描述阶段的预期产出形态。v0.5 定义以下核心注册表:

| Token | 预期产出 | 副作用预期 |
|---|---|---|
| `checklist` | 具体检查项、owner、状态字段与阻断项列表 | 通常为 `standard` 或 `readonly` |
| `comparison_table` | 围绕选项、供应商、团队或指标的结构化对比 | 通常为 `readonly` |
| `draft_content` | 供人工审阅的草稿文本,如帖子、邮件、笔记或发布文案 | 通常为 `standard` |
| `reminder` | 简明提醒或确认提示 | 通常为 `readonly` |
| `report` | 摘要报告、指标复盘或调研结果 | 通常为 `readonly` |
| `scrape` | 外部信息采集与规范化 | 通常为 `readonly`;**MUST** 遵守第 11 节 |
| `purchase_order` | 准备审批或执行的采购请求 | `standard`,外部副作用执行前必须经过事实源授权 |

规范性规则:

- 核心注册 token 是稳定的。后续版本 **MUST NOT** 以不兼容方式改变既有 token 语义。
- 生产者 **SHOULD** 选择最贴合产出物的核心 token。若没有合适 token,**MAY** 输出以 `x-` 开头的实验动作 token。
- 实验 token 不保证互操作。消费者 **MAY** 按通用任务执行,但 **MUST NOT** 从 token 名称推断副作用授权。
- `STAGE-ACTION` 不授予权限。执行权限由 `X-FLOATBOAT-EXECUTION-MODE`、`DRY-RUN`、重试策略与事实源授权模型决定。

---

## 10. 编码规则 (Encoding)

### 10.1 字符转义

`X-FLOATBOAT-*` 的文本值按 RFC 5545 §3.3.11 的 TEXT 规则转义:

| 原字符 | 转义为 |
|---|---|
| `\`(反斜杠) | `\\` |
| `,`(半角逗号) | `\,` |
| `;`(半角分号) | `\;` |
| 换行 | `\n`(字面两字符) |

注:全角标点(`，` `；` `。`)为普通字符,**MUST NOT** 转义。生产者 **SHOULD** 使模板正文与原始目标使用同一套标点,否则展开结果与原文不一致。本规则的例外见第 10.3 节(`OBJECTIVE-REF`)与第 10.4 节(结构化 token 列表),其中分隔符具有结构含义。

### 10.2 行折叠

- 任一内容行的 UTF-8 字节数超过 75 时 **MUST** 折行。
- 折行 **MUST** 在内容行的合适位置插入 CRLF,并使续行以单个 SPACE 或 TAB 开头;解除折行时移除该 "CRLF + 空白" 序列。
- 折行 **MUST NOT** 切断一个多字节 UTF-8 序列;折点 **MUST** 落在 Unicode 码点边界。
- 中文为三字节字符,约每 25 字即达上限。

### 10.3 引用值编码(mini-format)

`X-FLOATBOAT-OBJECTIVE-REF` 的值采用 `key=value(,key=value)*` 微格式,其中 `,` 与 `=` 为**结构性分隔符**,以原字符写出(不施加 10.1 的逗号转义)。若某个 `value` 自身需包含字面的 `,`、`=` 或 `;`,生产者 **MUST** 对其按 RFC 3986 百分号编码(`%2C` / `%3D` / `%3B`),消费者在第 8.2 步解析后 **MUST** 解码。

其它使用 `;` 作内部分隔的结构化值(如 `RETRY-POLICY`、`LUNAR-RULE`)中的 `;` 属普通 TEXT 字符,**MUST** 按 10.1 转义为 `\;`。

### 10.4 结构化 Token 列表 (Structured Token Lists)

部分属性定义的是逗号分隔的短 token 列表,而非自由文本值。本版本中,该规则适用于 `X-FLOATBOAT-OUTPUT-CHANNEL` 与 `X-FLOATBOAT-STAGE-DEPENDS-ON`。

对这些属性:

- 逗号是结构性分隔符,**MUST** 写作字面 `,`,不得写作 `\,`;
- token 去除可选首尾空白后 **MUST** 非空;
- token **SHOULD** 使用稳定的 ASCII 标识符(`A-Z`、`a-z`、`0-9`、`_`、`-`、`+`、`.`);
- 若未来某个 token 值需要包含字面的 `,`、`=` 或 `;`,生产者 **MUST** 按 RFC 3986 百分号编码,消费者 **MUST** 在分割后解码。

消费者 **MUST** 在解除行折叠后、把值当作通用 RFC 5545 TEXT 处理前,先执行属性特定的结构化解析。

---

## 11. 安全考量 (Security Considerations)

`.ics` 文件常被导出、通过邮件/链接分享、被第三方服务缓存或索引、随设备备份。因此:

下列内容 **MUST NOT** 出现在任何 `X-FLOATBOAT-*` 属性中:

| 类别 | 示例 | 正确做法 |
|---|---|---|
| 密钥 / 令牌 / Secret | Bot Token、Device Key、PAT、Bearer | 存服务端凭证库;`.ics` 仅放变量名 |
| 含签名的完整 Webhook URL | `https://hooks.example.com/x/y/z` | `OUTPUT-TARGET:webhook://{{HOOK_ID}}` |
| 个人身份信息 (PII) | 手机号、证件号、明文邮箱 | 占位符 `{{USER_PHONE}}`,真值在服务端 |
| 运行时状态 | 上次运行时间、错误堆栈、执行历史 | 存事实源,不回写 `.ics` |
| 环境/内网配置 | 数据库连接串、内网地址 | 服务端配置 |

附加要求:

- `INPUT-URI`、`OUTPUT-TARGET` 等 **MUST** 采用 `{{VAR_NAME}}` 占位符形式,真实值由消费者在服务端注入。Profile-version 12 生产者 **MUST** 在每个 `X-FLOATBOAT-INPUT-URI` 与 `X-FLOATBOAT-OUTPUT-TARGET` 中至少包含一个匹配 `{{[A-Z][A-Z0-9_]*}}` 的大写占位符。
- `X-FLOATBOAT-INPUT-URI` 与 `X-FLOATBOAT-OUTPUT-TARGET` **MUST NOT** 包含类似密钥的查询参数,如 `token=`、`access_token=`、`api_key=`、`key=`、`secret=`、`sig=`、`signature=`、`auth=`、`bearer=` 或 `password=`。
- `X-FLOATBOAT-OUTPUT-TARGET` **MUST NOT** 暴露裸 HTTP(S) hook/webhook URL。生产者 **SHOULD** 使用 `webhook://{{HOOK_ID}}` 这样的符号目标,并在事实源中解析真实地址。
- 消费者 **MUST NOT** 信任 `.ics` 中的自动化层为完整或未经篡改;关键配置 **MUST** 以事实源为准,并 **SHOULD** 以事件 `UID` 重新绑定(第 3.1、13 节)。
- 鉴于 `standard` 模式可能触达外部可见副作用,消费者 **MUST** 执行第 9.1 节的门控,并 **SHOULD** 在首次真实执行前要求带外授权。

---

## 12. 互操作性与客户端兼容 (Interoperability)

### 12.1 扩展属性与自定义 VALARM 的存活率(资料性)

| 客户端 | 只读导入 | 用户编辑后保存 | CalDAV 双向 | 多 VALARM | VALARM 内 X-prop |
|---|---|---|---|---|---|
| Apple Calendar | 多数保留 | 通常保留 | 服务器不改则存活 | 支持 | 多保留 |
| Google Calendar | 易丢非标 X-prop | 高概率丢失 | 不保留非标 X-prop | 可能截断 | 丢弃 |
| Outlook (Win/365) | 版本依赖 | 导出丢弃 | 不原生支持 CalDAV | 仅认第一个 | 丢弃 |
| Thunderbird | 一般保留 | 有丢失风险 | 已知 VALARM 同步缺陷 | 支持 | 不保证 |
| Fastmail | 原样存储 | 依赖客户端回写 | 服务端透传 | 支持 | 透传 |

结论:扩展属性在"只读导入"场景存活率尚可,在"编辑后保存"及"经 Google/Outlook 中转的 CalDAV 同步"中可靠性低。这是第 3.1 节(事实源在服务端、以 `UID` 重绑)与第 6.1 节(引擎不依赖 VALARM 存活)的直接依据。

### 12.2 官方 JSCalendar Projection

JSCalendar [RFC8984] 是 iCalendar 的 JSON 表示。从 v0.6 起,本规范为需要以 JSON 交换同一自动化事件的实现定义官方 Floatboat projection。

JSCalendar projection 是**伴随导出格式**,不是 `.ics` profile 的替代。输出 JSCalendar projection 的生产者 **MUST**:

- 为每个自动化 `VEVENT` 输出一个 JSCalendar `Event` 对象;
- 将普通展示字段(`UID`、`SUMMARY`、`DESCRIPTION`、`DTSTART`、`DTEND`)映射到 JSCalendar 对应字段;
- 将全部 Floatboat 自动化元数据放入名为 `x-floatboat` 的扩展对象;
- 将 `x-floatboat.exportSchema` 设为 `calendar-event-extension`;
- 将 `x-floatboat.profileVersion` 设为与 `X-FLOATBOAT-PROFILE-VERSION` 相同的整数;
- 将 `x-floatboat.exportProfile` 设为与对应 `.ics` 导出相同的 profile 边界;
- 保持第 3.1 节的事实源规则:JSON projection **MUST NOT** 包含机密、凭证、PII 或运行时状态。

推荐映射:

| iCalendar / Floatboat 来源 | JSCalendar projection |
|---|---|
| `VEVENT.UID` | `uid` |
| `SUMMARY` | `title` |
| `DESCRIPTION` | `description` |
| `DTSTART` + `DTEND` | `start`、`timeZone`、`duration` |
| `X-FLOATBOAT-EXPORT-SCHEMA` | `x-floatboat.exportSchema` |
| `X-FLOATBOAT-PROFILE-VERSION` | `x-floatboat.profileVersion` |
| `X-FLOATBOAT-EXPORT-PROFILE` | `x-floatboat.exportProfile` |
| 身份/上下文属性 | `x-floatboat.providerKind`、`eventId`、`bindingId`、`taskId`、`workspace.id`、`workspace.name` |
| 控制属性 | `x-floatboat.automationStatus`、`executionMode`、`urgency` |
| 输入属性 | `x-floatboat.input.source`、`input.uri` |
| 输出属性 | `x-floatboat.output.channels`、`output.target`、`output.alertChannel` |
| 重试 / 超时 / dry-run | `x-floatboat.retryPolicy`、`timeout`、`dryRun` |
| `PROMPT-TEMPLATE` | `x-floatboat.promptTemplates[]` |
| 每个 Floatboat 阶段 `VALARM` | `x-floatboat.stages[]` |
| 阶段 `TRIGGER` | `stages[].trigger`,使用 JSCalendar trigger 对象 |
| `STAGE-DEPENDS-ON` / `DEPENDENCY-POLICY` | `stages[].dependsOn[]` / `dependencyPolicy` |

对阶段 trigger 对象,相对 iCalendar `TRIGGER;RELATED=START:-P14D` **SHOULD** 投影为:

```json
{
  "@type": "OffsetTrigger",
  "relativeTo": "start",
  "offset": "-P14D"
}
```

规范性约束:

- `x-floatboat.stages[]` 的顺序 **SHOULD** 遵循解析后的触发时刻,但消费者 **MUST** 使用 `stages[].id` 而非数组位置作为阶段身份。
- `stages[].id` **MUST** 等于来源 `X-FLOATBOAT-STAGE-ID`。
- `stages[].dependsOn[]` **MUST** 使用阶段 ID,不得使用 JSCalendar 数组索引或 alert ID。
- JSCalendar projection **MAY** 包含原生 JSCalendar `alerts`,但 Floatboat 阶段语义以 `x-floatboat.stages[]` 为权威。
- 同一事件同时存在 `.ics` 与 JSCalendar projection 时,消费者 **SHOULD** 以事实源为权威,并使用 `UID` 与 Floatboat ID 对快照做重合并。
- `public-snapshot` JSCalendar projection **MUST NOT** 输出任何 schema-alignment 导出策略为 `trusted-feed-only`、`source-of-truth-only` 或 `forbidden-runtime-state` 的 `x-floatboat` 路径。
- `trusted-extended-feed` JSCalendar projection **MUST NOT** 输出 `source-of-truth-only` 或 `forbidden-runtime-state` 路径;在去重或重绑需要时 **MAY** 输出 trusted-feed-only 不透明 ID。
- Profile-version 12 JSCalendar 生产者 **MUST** 套用与 `.ics` 相同的安全目标规则:`x-floatboat.input.uri` 与 `x-floatboat.output.target` 存在时 **MUST** 包含匹配 `{{[A-Z][A-Z0-9_]*}}` 的大写服务端注入占位符,**MUST NOT** 包含类似 token 的查询参数,且 `x-floatboat.output.target` **MUST NOT** 暴露裸 HTTP(S) hook/webhook URL。

### 12.3 Floatboat 内部 Schema 对齐

v0.12 在 v0.11 合规报告基础上,把 JSCalendar projection 纳入与 `.ics` 相同的导出 profile 与安全占位符边界校验。公开字段名与当前 Floatboat 桌面端/领域 schema 对齐,但不把内部数据库 schema 变成本规范的传输协议。生成文件 `examples/schema-alignment.json` 与 `examples/conformance-report.json` 是本节的机器可校验伴随物。

规范性对齐规则:

- 生产者 **MUST** 选择导出 profile:public snapshot 或 trusted extended feed(见 5.2.1),且 profile-version 12 生产者 **SHOULD** 用 `X-FLOATBOAT-EXPORT-PROFILE` 或 JSCalendar 中的 `x-floatboat.exportProfile` 声明。该 profile 决定是否可输出不透明身份字段。
- `public-snapshot` 生产者 **MUST NOT** 输出任何 schema-alignment 导出策略为 `trusted-feed-only` 或 `forbidden-runtime-state` 的字段。这包括 `X-FLOATBOAT-EVENT-ID`、`X-FLOATBOAT-BINDING-ID`、`X-FLOATBOAT-TASK-ID`、`X-FLOATBOAT-WORKSPACE-ID`、`X-FLOATBOAT-WORKSPACE-NAME`、`X-FLOATBOAT-AUTOMATION-STATUS` 与 `X-FLOATBOAT-EXECUTION-MODE`。
- `trusted-extended-feed` 生产者 **MUST NOT** 输出 schema-alignment 导出策略为 `forbidden-runtime-state` 的字段;在去重或重绑需要时 **MAY** 输出 `trusted-feed-only` 字段。
- 一致性 v0.12 生产者 **MUST NOT** 输出运行时状态,如 `X-FLOATBOAT-LAST-RUN-STATUS`、运行 attempt、runtime session ID、错误栈或执行历史。
- 内部 `sourceEventId`、`originSourceEventId` 等来源链接属于事实源字段。生产者 **MUST NOT** 为它们发明公开的 `X-FLOATBOAT-SOURCE-EVENT-ID` 属性。
- `X-FLOATBOAT-EXECUTION-MODE` 映射到内部 `AutomationTaskExecutionMode`,因此使用小写 `readonly` 或 `standard`。Trust level、action capabilities 与细粒度授权仍只存在于事实源。

关键映射摘要:

| 内部字段 | Wire 字段 | 导出 profile |
|---|---|---|
| `CalendarEvent.providerKind` | `X-FLOATBOAT-PROVIDER-KIND` / `x-floatboat.providerKind` | Public snapshot 或 trusted feed |
| `CalendarEvent.id` | `X-FLOATBOAT-EVENT-ID` / `x-floatboat.eventId` | 仅 trusted feed |
| `AutomationProfile.bindingId` | `X-FLOATBOAT-BINDING-ID` / `x-floatboat.bindingId` | 仅 trusted feed |
| `AutomationProfile.taskId` | `X-FLOATBOAT-TASK-ID` / `x-floatboat.taskId` | 仅 trusted feed |
| `AutomationProfile.workspaceId/name` | `X-FLOATBOAT-WORKSPACE-ID` / `X-FLOATBOAT-WORKSPACE-NAME` | 仅 trusted feed;public export 需用户显式同意 |
| `AutomationProfile.status` | `X-FLOATBOAT-AUTOMATION-STATUS` / `x-floatboat.automationStatus` | 仅 trusted feed |
| `AutomationProfile.executionMode` | `X-FLOATBOAT-EXECUTION-MODE` / `x-floatboat.executionMode` | 仅 trusted feed |
| `AutomationTriggerPolicy` | `VALARM.TRIGGER` 或 legacy `X-FLOATBOAT-AUTOMATION-TRIGGER-*` | Public snapshot 或 trusted feed |
| `TaskSpec.objective` | `X-FLOATBOAT-OBJECTIVE-REF` / legacy `X-FLOATBOAT-AUTOMATION-OBJECTIVE` | Public snapshot 或 trusted feed |
| `sourceEventId`、`originSourceEventId`、trust policy、action capabilities | 无公开 wire 字段 | 仅事实源 |
| `lastRunStatus`、run attempt、runtime session、错误 | 无一致性 v0.12 wire 字段 | 禁止的运行时状态 |

Conformance report 要求:

- `examples/conformance-report.json` **MUST** 至少包含每一种已生成有效 `.ics` 导出 profile 的正例,并至少包含一个 JSCalendar projection 正例。
- 它 **MUST** 包含下列 `.ics` 负例:public snapshot 泄漏 trusted-feed-only 身份/控制字段;trusted feed 泄漏禁止的运行时状态;profile-version 12 snapshot 缺失 `X-FLOATBOAT-EXPORT-PROFILE`;`INPUT-URI` 缺少占位符;`INPUT-URI` 包含类似密钥的查询参数;`OUTPUT-TARGET` 暴露裸 hook/webhook URL。
- 它 **MUST** 包含等价 JSCalendar 负例,证明 `x-floatboat.exportProfile`、trusted-feed-only 路径、运行态/事实源路径、`x-floatboat.input.uri` 与 `x-floatboat.output.target` 会按同一边界校验。
- 除非每个正例均被接受、每个负例均因预期字段被拒绝,否则本规范版本 **MUST NOT** 被视为内部一致。

---

## 13. 版本与迁移 (Versioning and Migration)

| 场景 | 要求 |
|---|---|
| 修改提示词措辞(语义不变) | 同 `ID`,递增 `VERSION` |
| 修改占位符名称 | 破坏性变更,**SHOULD** 新建 `ID` |
| 弃用旧模板 | 保留正文,事件不再引用 |
| v0.1 → v0.2 | 消费者 **MUST** 兼容读取 legacy 单触发与 `AUTOMATION-OBJECTIVE`;生产者导出时 **SHOULD** 改写为 `VALARM` 阶段与 `OBJECTIVE-REF`,并置 `PROFILE-VERSION:2` |
| v0.2 → v0.3 | 未实现任务链的消费者 **MUST** 忽略依赖字段;生产者若输出 `STAGE-DEPENDS-ON` 或 `DEPENDENCY-POLICY`,**MUST** 置 `PROFILE-VERSION:3` |
| v0.3 → v0.4 | 生产者若输出非时间 `TRIGGER-CONDITION`,**MUST** 使用 Level 1 文法并置 `PROFILE-VERSION:4`;无法解析该文法的消费者 **MUST NOT** 触发非时间任务 |
| v0.4 → v0.5 | 生产者若输出 `STAGE-ACTION`,**MUST** 使用核心注册表或实验 `x-...` token 并置 `PROFILE-VERSION:5`;消费者 **SHOULD** 将不认识的合法动作降级为通用任务 |
| v0.5 → v0.6 | 生产者若输出 JSCalendar projection,**MUST** 将 Floatboat 自动化元数据放入 `x-floatboat`,并设置 `x-floatboat.profileVersion:6` |
| v0.6 → v0.7 | 生产者若输出 Level 2 `TRIGGER-CONDITION` 函数,**MUST** 置 `PROFILE-VERSION:7`;仅支持 Level 1 的消费者 **MUST NOT** 触发这些任务 |
| v0.7 → v0.8 | 生产者 **MUST** 输出小写 `readonly` / `standard` 执行模式、**MUST** 选择导出 profile、且 **MUST NOT** 输出运行时状态;消费者 **SHOULD** 接受 legacy `READONLY` / `ASSIST` / `AUTONOMOUS` 别名 |
| v0.8 → v0.9 | 声明 `X-FLOATBOAT-EXPORT-PROFILE:public-snapshot` 的生产者 **MUST NOT** 输出 `trusted-feed-only` 字段;生成示例新增 `public-snapshot.ics`,校验器会按导出 profile 检查每个生成 `.ics` |
| v0.9 → v0.10 | 生成的 conformance report **MUST** 包含导出 profile 正例与负例,证明 public 泄漏、trusted-feed 运行态、缺失 export profile 会被拒绝 |
| v0.10 → v0.11 | `INPUT-URI` 与 `OUTPUT-TARGET` **MUST** 使用安全占位符,且 **MUST NOT** 暴露类似密钥的查询参数或裸 hook/webhook URL;conformance report 包含这些场景的负例 |
| v0.11 → v0.12 | JSCalendar projection **MUST** 遵守与 `.ics` 相同的导出 profile 和安全目标边界;生成合规报告包含 JSCalendar 正例与负例 |
| 客户端编辑回流 | 以 `UID` 回事实源重绑;缺失的自动化层 **MUST** 从事实源补全 |

---

## 14. 参考文献 (References)

### 14.1 规范性引用 (Normative References)

- **[RFC2119]** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, 1997.
- **[RFC8174]** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, 2017.
- **[RFC5545]** Desruisseaux, B., Ed., "Internet Calendaring and Scheduling Core Object Specification (iCalendar)", RFC 5545, 2009.
- **[RFC9074]** Daboo, C., et al., "VALARM Extensions for iCalendar", RFC 9074, 2021.
- **[RFC5646]** Phillips, A., Davis, M., "Tags for Identifying Languages", BCP 47, RFC 5646, 2009.
- **[RFC3986]** Berners-Lee, T., et al., "Uniform Resource Identifier (URI): Generic Syntax", STD 66, RFC 3986, 2005.
- **[ISO8601]** ISO 8601, "Date and time — Representations for information interchange".

### 14.2 资料性引用 (Informative References)

- **[RFC7529]** Daboo, C., Lemonnier, G., "Non-Gregorian Recurrence Rules in iCalendar", RFC 7529, 2015.
- **[RFC8984]** Jenkins, N., Stepanek, R., "JSCalendar: A JSON Representation of Calendar Data", RFC 8984, 2021.
- **[RFC5546]** Daboo, C., Ed., "iCalendar Transport-Independent Interoperability Protocol (iTIP)", RFC 5546, 2009.
- **[AOE-RESEARCH]** 自动化任务调研(13 篇场景与框架文档),2026。

---

## 附录 A. 字段索引 (Field Index)

均以 `X-FLOATBOAT-` 为前缀。

- **日历级**:`EXPORT-SCHEMA`、`PROFILE-VERSION`、`EXPORT-PROFILE`、`PROMPT-TEMPLATE`
- **事件级-身份/上下文**:`PROVIDER-KIND`、`EVENT-ID`、`BINDING-ID`、`TASK-ID`、`WORKSPACE-ID`、`WORKSPACE-NAME`
- **事件级-控制**:`EXECUTION-MODE`、`AUTOMATION-STATUS`、`URGENCY`
- **事件级-目标**:`OBJECTIVE-REF`、`AUTOMATION-OBJECTIVE`(legacy)
- **事件级-触发**:`TRIGGER-TYPE`、`TRIGGER-CONDITION`、`AUTOMATION-TRIGGER-ANCHOR`(legacy)、`AUTOMATION-TRIGGER-OFFSET-SECONDS`(legacy)、`AUTOMATION-TRIGGER-AT`(legacy)
- **事件级-IO/可观测**:`INPUT-SOURCE`、`INPUT-URI`、`OUTPUT-CHANNEL`、`OUTPUT-TARGET`、`ALERT-CHANNEL`、`RETRY-POLICY`、`TIMEOUT`、`DRY-RUN`、`ROLLBACK-HINT`
- **事件级-递归**:`RECUR-TYPE`、`LUNAR-RULE`、`JIEQI`、`RESCHEDULE-RULE`
- **阶段级(VALARM 内)**:`STAGE-ID`、`STAGE-ACTION`、`STAGE-DEPENDS-ON`、`DEPENDENCY-POLICY`、`OBJECTIVE-REF`/`OBJECTIVE`、`OUTPUT-CHANNEL`/`OUTPUT-TARGET`(覆盖)、`EXECUTION-MODE`(覆盖)

## 附录 B. 示例 (Examples)

| 文件 | 说明 |
|---|---|
| `examples/before.ics` | 原始展开版(2 事件,单触发,目标内联) |
| `examples/after.ics` | 模板 DRY 重写,展开后的 objective 与 `before.ics` 逐字等价 |
| `examples/public-snapshot.ics` | v0.12 public-snapshot 示例,省略 trusted-feed-only 身份/控制字段和运行时状态 |
| `examples/multi-stage.ics` | 多阶段 `VALARM` + 阶段依赖 + 输出渠道 + 执行模式 + 递归(产品发布 T−14 → T+1)。该示例代表一个已批准的任务,故采用 `standard` 模式且 `DRY-RUN:FALSE`;按第 5.2.5 节,新授权的 `standard` 自动化首次上线 **SHOULD** 改用 `DRY-RUN:TRUE`。 |
| `examples/threshold-trigger.ics` | 非时间 `THRESHOLD` 触发示例,使用 Level 1 `TRIGGER-CONDITION` 表达式 |
| `examples/trend-trigger.ics` | 使用 v0.7 Level 2 条件函数的非时间 `THRESHOLD` 触发示例 |
| `examples/jscalendar-multi-stage.json` | 多阶段发布示例的官方 JSCalendar projection |
| `examples/schema-alignment.json` | v0.12 内部 schema 对齐与导出 profile 策略矩阵 |
| `examples/conformance-report.json` | v0.12 iCalendar 与 JSCalendar 导出 profile / 安全占位符正例/负例合规报告 |
| `tools/build_examples.py` | 生成上述示例并执行折行、依赖、阶段动作、JSCalendar、JSCalendar 导出/安全、schema 对齐、导出 profile、安全占位符、负例、条件、等价性校验 |

## 附录 C. 变更历史 (Change Log)

- **0.12(修订,2026-06-09)**:不改变 profile-version 12 字段集的编辑性与合规性修订。修正 `PROFILE-VERSION` 取值表述为 `12`;将执行模式与阶段动作要求改写为版本相对、按是否输出生效的措辞。为 Level 2「仅用于比较」规则补入 `COUNT`,并将 8 个 Level 2 函数名列为保留字;为条件文法补充词法/空白规则,并说明不支持通用 `NOT` 运算符。以 `(ID, VERSION)` 作为模板唯一键,`LANG` 仅作标注。将 `OUTPUT-TARGET` 重定义为主 `OUTPUT-CHANNEL` token 的 **OPTIONAL** 提示(其余渠道目标由事实源解析),澄清阶段覆盖交互,并新增「`OUTPUT-TARGET` 仅在有非空 `OUTPUT-CHANNEL` 时出现」的生成示例校验。在第 4.1 节新增生产者要求:作为可执行任务导出时须同时带明确触发与输出渠道。新增关于非 IANA 模板参数名与 `DRY-RUN:FALSE` 多阶段示例的参考性说明。
- **0.12**(2026-06-08):将导出 profile 与安全目标合规校验扩展到 JSCalendar projection,新增 JSON 正例与负例。
- **0.11**(2026-06-08):新增 `INPUT-URI` 与 `OUTPUT-TARGET` 的安全占位符机器校验,包含缺少占位符、类似密钥查询参数、裸 hook/webhook URL 等负例。
- **0.10**(2026-06-08):新增 conformance report,包含导出 profile 正例与必须被拒绝的内置负例。
- **0.9**(2026-06-08):新增生成的 `public-snapshot.ics` 示例和导出 profile 合规校验;`public-snapshot` 现在可机器检查地排除 trusted-feed-only 字段与禁止的运行时状态。
- **0.8**(2026-06-08):对齐 Floatboat 内部 calendar/automation schema 字段名,定义 public snapshot 与 trusted feed 导出 profile,将执行模式规范 token 改为 `readonly` / `standard` 并保留 legacy 别名,新增 schema-alignment 生成与校验。
- **0.7**(2026-06-08):新增用于时间窗口、聚合、变化率与正则匹配的 Level 2 `TRIGGER-CONDITION` 函数;新增 `trend-trigger.ics`。
- **0.6**(2026-06-08):定义 `x-floatboat` 下的官方 JSCalendar projection,新增 `jscalendar-multi-stage.json`,并加入与 `.ics` 阶段结构的一致性校验。
- **0.5**(2026-06-08):将 `STAGE-ACTION` 从开放推荐集提升为稳定核心注册表,并允许 `x-...` 实验扩展 token;生成示例新增阶段动作校验。
- **0.4**(2026-06-08):标准化非时间触发的 Level 1 `TRIGGER-CONDITION` 表达式文法,新增阈值触发示例,并为生成示例加入条件语法校验。
- **0.3**(2026-06-08):新增阶段依赖图(`STAGE-DEPENDS-ON`、`DEPENDENCY-POLICY`)、结构化 token 列表编码规则,并在生成的多阶段示例中加入依赖校验。
- **0.2**(2026-05-29):新增多阶段 `VALARM` 触发、`TRIGGER-TYPE`、递归(`RECUR-TYPE`/农历/节气/工作日顺延)、输入输出与可观测属性族、`URGENCY`、标准化执行模式、安全考量章节、与 JSCalendar 的关系;修正示例的 emoji/标点/折行等价性;文档形式升级为规范标准。
- **0.1**:首版,定义 `PROMPT-TEMPLATE` 与 `OBJECTIVE-REF`、单触发、兼容性矩阵。

## 附录 D. 后续工作 (Future Work)

- 反向压缩工具:展开 `.ics` → 抽取模板 → 生成多阶段形式。
- 真机兼容性实测,以观察结果和日期回填存活矩阵。
