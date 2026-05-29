# Floatboat iCalendar 自动化扩展规范

> 语言 / Languages: [English](./SPEC.md) · **简体中文**
>
> 英文版 `SPEC.md` 为权威规范(normative);本中文版为便利译本,如有歧义以英文为准。

**Floatboat iCalendar Automation Extension Specification**

| 项 | 值 |
|---|---|
| 文档标识 | `FB-ICAL-AUTO` |
| 规范版本 | 0.2 |
| Profile 标识 | `calendar-event-extension`(`X-FLOATBOAT-PROFILE-VERSION:2`) |
| 文档状态 | **草案标准 (Draft Standard)** —— 尚未提交 Floatboat 官方审定 |
| 发布日期 | 2026-05-29 |
| 基础标准 | RFC 5545 (iCalendar)、RFC 9074 (VALARM Extensions) |
| 需求来源 | 自动化任务调研(13 篇场景与框架文档) |
| 语言 | 中文正文 + BCP 14 英文需求关键词 |

---

## 摘要 (Abstract)

本规范在 iCalendar [RFC5545] 之上定义一组以 `X-FLOATBOAT-` 为前缀的扩展属性,以及在 `VALARM` 告警组件内承载的同前缀子属性,用于把一个标准日历事件(`VEVENT`)声明为一项或多项**由 AI Agent 在指定时机自动执行的任务**。

本规范仅使用 RFC 5545 明确允许的扩展点(`x-prop`),不引入新的顶层组件;普通日历客户端 **可(MAY)** 忽略全部扩展属性而不影响事件的正常显示。规范覆盖:可复用提示词模板与引用、基于 `VALARM` 的多阶段(T−N / T+N)触发、重复事件(含农历/节气)的处理、输入与输出渠道声明、执行模式与可观测性、字符编码,以及安全考量。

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
- 附录 D. 未决问题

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

---

## 4. 一致性 (Conformance)

### 4.1 生产者一致性 (Conforming Producer)

一个一致性生产者 **MUST**:

- 输出合法的 RFC 5545 文档,且满足 P2(展示无损);
- 在 `VCALENDAR` 上声明 `X-FLOATBOAT-EXPORT-SCHEMA` 与 `X-FLOATBOAT-PROFILE-VERSION`;
- 对所有 `X-FLOATBOAT-*` 属性遵守本规范的语法、基数与编码要求(第 5、10 节);
- 不在任何 `X-FLOATBOAT-*` 属性中写入第 11 节列出的禁放内容。

### 4.2 消费者一致性 (Conforming Consumer)

一个一致性消费者 **MUST**:

- 正确解析行折叠与字符转义(第 10 节)后再解释属性值;
- 实现第 8.2 节的模板展开算法;
- 遵守第 9 节的执行模式语义,尤其是 `AUTONOMOUS` 的门控;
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
- 值:正整数。本规范对应值为 `2`。
- 规则:消费者 **MUST** 据此判定可用字段集;遇到更高版本时 **SHOULD** 按 4.3 节降级处理。

**`X-FLOATBOAT-PROMPT-TEMPLATE`**
- 位置/基数:`VCALENDAR`,**0..n**(以 `ID` 区分)。
- 参数:`ID`(**REQUIRED**,模板唯一标识,建议 kebab-case)、`VERSION`(**RECOMMENDED**,正整数)、`LANG`(**OPTIONAL**,BCP 47 [RFC5646] 语言标签)。
- 值:提示词正文,**MAY** 含 `{{name}}` 形式占位符;变量名建议 snake_case。
- 规则:同一 `ID` 的多个版本 **MAY** 并存。模板由第 8 节的引用与展开机制消费。

### 5.2 事件组件级属性 (Event Component)

置于 `VEVENT` 内。

#### 5.2.1 身份属性(透传)

下列属性为引擎内部标识,对消费者 **MAY** 不透明;生产者 **SHOULD** 原样保留。各属性基数均为 `VEVENT` **0..1**。

| 属性 | 值 |
|---|---|
| `X-FLOATBOAT-PROVIDER-KIND` | 提供方类别,如 `floatboat_calendar` |
| `X-FLOATBOAT-EVENT-ID` | 事件内部 ID |
| `X-FLOATBOAT-BINDING-ID` | 绑定 ID |
| `X-FLOATBOAT-TASK-ID` | 关联的自动化任务 ID |

#### 5.2.2 核心控制属性

**`X-FLOATBOAT-EXECUTION-MODE`**
- 位置/基数:`VEVENT` **0..1**;**MAY** 在 `VALARM` 内出现以覆盖单阶段。
- 值:`READONLY` | `ASSIST` | `AUTONOMOUS`(语义见第 9.1 节)。
- 规则:省略时消费者 **MUST** 取 `READONLY`。值为 `AUTONOMOUS` 时,生产者 **MUST** 同时提供非空 `X-FLOATBOAT-RETRY-POLICY`,消费者 **SHOULD** 在首次激活前以 `DRY-RUN:TRUE` 演练。
- 示例:`X-FLOATBOAT-EXECUTION-MODE:ASSIST`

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
- 位置/基数:`VEVENT` **0..1**。值:条件表达式,如 `PM25>75`、`INVENTORY_SKU_007<50`。
- 规则:当 `TRIGGER-TYPE` 非 `TIME` 时 **REQUIRED**;表达式所引用的数据来源 **MUST** 经 `INPUT-*` 声明。表达式文法在本版本中未标准化(见附录 D)。

**legacy 单触发**:`X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR`(`start` | `end`)与 `X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS`(整数秒,负值表示锚点之前)。二者为 v0.1 的单阶段表示;消费者 **MUST** 将其等价解释为一个 `TRIGGER;RELATED=<anchor>` 偏移的单阶段(见第 6 节)。新生产者 **SHOULD** 改用 `VALARM` 阶段。

#### 5.2.5 输入 / 输出 / 可观测属性

均位于 `VEVENT`,基数 **0..1**;`OUTPUT-CHANNEL`、`EXECUTION-MODE` 等 **MAY** 在 `VALARM` 内被阶段覆盖。

| 属性 | 值 / 示例 | 规则 |
|---|---|---|
| `X-FLOATBOAT-INPUT-SOURCE` | `RSS`/`API`/`WEBHOOK`/`EMAIL`/`FORM`/`SENSOR`/`FILE`/`NONE` | 输入入口类别 |
| `X-FLOATBOAT-INPUT-URI` | `https://rsshub.app/.../{{USER_ID}}` | **MUST** 为占位符形式;**MUST NOT** 含密钥/签名(第 11 节) |
| `X-FLOATBOAT-OUTPUT-CHANNEL` | `FEISHU,BARK,NOTION` | 逗号分隔的渠道枚举,至少一项 |
| `X-FLOATBOAT-OUTPUT-TARGET` | `feishu://chat/{{CHAT_ID}}` | 渠道目标;**MUST** 为占位符形式 |
| `X-FLOATBOAT-ALERT-CHANNEL` | `BARK` | 失败告警专用渠道;**SHOULD** 与业务输出渠道分离 |
| `X-FLOATBOAT-RETRY-POLICY` | `MAX=3;INTERVAL=5m;BACKOFF=exponential` | 结构化重试策略;值内 `;` **MUST** 按 10.1 转义为 `\;` |
| `X-FLOATBOAT-TIMEOUT` | `PT10M` | 单次执行超时,ISO 8601 Duration |
| `X-FLOATBOAT-DRY-RUN` | `TRUE` / `FALSE` | 演练模式;`AUTONOMOUS` 首次上线 **SHOULD** 为 `TRUE` |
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
- 值(推荐集,本版本为开放集):`checklist` | `comparison_table` | `draft_content` | `reminder` | `report` | `scrape` | `purchase_order`。
- 规则:供消费者选择产出形态;未知值 **SHOULD** 按通用任务处理。

**阶段目标**:每个阶段 **MUST** 恰好提供 `X-FLOATBOAT-OBJECTIVE-REF`(语法同 5.2.3)或 `X-FLOATBOAT-OBJECTIVE`(内联文本)之一。

**阶段级覆盖**:`X-FLOATBOAT-OUTPUT-CHANNEL`、`X-FLOATBOAT-OUTPUT-TARGET`、`X-FLOATBOAT-EXECUTION-MODE` **MAY** 出现在 `VALARM` 内,覆盖同名事件级属性,仅对该阶段生效。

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
- 阶段的执行顺序由各自 `TRIGGER` 的解析时刻决定;本规范不定义超出时间顺序的阶段依赖关系(见附录 D)。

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
2. 收集所有 `X-FLOATBOAT-PROMPT-TEMPLATE`,按 `ID` 建立索引,记录其正文与 `VERSION`/`LANG`。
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
| `READONLY` | 仅读取数据、生成报告/摘要,直接执行 | 无写副作用 |
| `ASSIST` | 生成结果但暂存为草稿/待办,须人工审阅后方可发布 | 仅写草稿区 |
| `AUTONOMOUS` | 可执行有副作用的写操作(写库、发消息、调用外部 API) | 真实副作用 |

门控要求:

- 省略 `EXECUTION-MODE` 时,消费者 **MUST** 以 `READONLY` 执行。
- 消费者 **MUST NOT** 在缺少非空 `X-FLOATBOAT-RETRY-POLICY` 的情况下以 `AUTONOMOUS` 执行带副作用的操作。
- 阶段级 `EXECUTION-MODE` 覆盖事件级,且仅对该阶段生效。

### 9.2 可观测与可恢复

- 消费者 **SHOULD** 通过 `X-FLOATBOAT-ALERT-CHANNEL` 发送失败告警,且该渠道 **SHOULD** 独立于业务输出渠道,以避免主渠道故障导致的静默失败。
- 消费者 **SHOULD** 遵守 `X-FLOATBOAT-RETRY-POLICY` 与 `X-FLOATBOAT-TIMEOUT`;超出重试上限后 **MUST** 触发告警而非静默放弃。
- 当 `X-FLOATBOAT-DRY-RUN:TRUE` 时,消费者 **MUST NOT** 产生任何外部可见副作用,仅产出演练结果。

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

注:全角标点(`，` `；` `。`)为普通字符,**MUST NOT** 转义。生产者 **SHOULD** 使模板正文与原始目标使用同一套标点,否则展开结果与原文不一致。本规则的例外见第 10.3 节(`OBJECTIVE-REF` 的结构性分隔符)。

### 10.2 行折叠

- 任一内容行的 UTF-8 字节数超过 75 时 **MUST** 折行。
- 折行 **MUST** 在内容行的合适位置插入 CRLF,并使续行以单个 SPACE 或 TAB 开头;解除折行时移除该 "CRLF + 空白" 序列。
- 折行 **MUST NOT** 切断一个多字节 UTF-8 序列;折点 **MUST** 落在 Unicode 码点边界。
- 中文为三字节字符,约每 25 字即达上限。

### 10.3 引用值编码(mini-format)

`X-FLOATBOAT-OBJECTIVE-REF` 的值采用 `key=value(,key=value)*` 微格式,其中 `,` 与 `=` 为**结构性分隔符**,以原字符写出(不施加 10.1 的逗号转义)。若某个 `value` 自身需包含字面的 `,`、`=` 或 `;`,生产者 **MUST** 对其按 RFC 3986 百分号编码(`%2C` / `%3D` / `%3B`),消费者在第 8.2 步解析后 **MUST** 解码。

其它使用 `;` 作内部分隔的结构化值(如 `RETRY-POLICY`、`LUNAR-RULE`)中的 `;` 属普通 TEXT 字符,**MUST** 按 10.1 转义为 `\;`。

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

- `INPUT-URI`、`OUTPUT-TARGET` 等 **MUST** 采用 `{{VAR_NAME}}` 占位符形式,真实值由消费者在服务端注入。
- 消费者 **MUST NOT** 信任 `.ics` 中的自动化层为完整或未经篡改;关键配置 **MUST** 以事实源为准,并 **SHOULD** 以事件 `UID` 重新绑定(第 3.1、13 节)。
- 鉴于 `AUTONOMOUS` 模式可产生不可逆副作用,消费者 **MUST** 执行第 9.1 节的门控,并 **SHOULD** 对此类事件要求带外授权。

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

### 12.2 与 JSCalendar 的关系(资料性)

JSCalendar [RFC8984] 是 iCalendar 的 JSON 表示,其告警(alert)模型更结构化(`OffsetTrigger` 含 `relativeTo`/`offset`、内建 `acknowledged`),扩展采用域名前缀而非 `X-`。建议实现以 JSCalendar 风格的 JSON 作为内部权威表示,而以本规范的 `.ics` 作为对外导出格式;在客户端原生支持成熟前,不建议将 JSCalendar 作为主要导出格式。

---

## 13. 版本与迁移 (Versioning and Migration)

| 场景 | 要求 |
|---|---|
| 修改提示词措辞(语义不变) | 同 `ID`,递增 `VERSION` |
| 修改占位符名称 | 破坏性变更,**SHOULD** 新建 `ID` |
| 弃用旧模板 | 保留正文,事件不再引用 |
| v0.1 → v0.2 | 消费者 **MUST** 兼容读取 legacy 单触发与 `AUTOMATION-OBJECTIVE`;生产者导出时 **SHOULD** 改写为 `VALARM` 阶段与 `OBJECTIVE-REF`,并置 `PROFILE-VERSION:2` |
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

- **日历级**:`EXPORT-SCHEMA`、`PROFILE-VERSION`、`PROMPT-TEMPLATE`
- **事件级-身份**:`PROVIDER-KIND`、`EVENT-ID`、`BINDING-ID`、`TASK-ID`
- **事件级-控制**:`EXECUTION-MODE`、`AUTOMATION-STATUS`、`URGENCY`
- **事件级-目标**:`OBJECTIVE-REF`、`AUTOMATION-OBJECTIVE`(legacy)
- **事件级-触发**:`TRIGGER-TYPE`、`TRIGGER-CONDITION`、`AUTOMATION-TRIGGER-ANCHOR`(legacy)、`AUTOMATION-TRIGGER-OFFSET-SECONDS`(legacy)
- **事件级-IO/可观测**:`INPUT-SOURCE`、`INPUT-URI`、`OUTPUT-CHANNEL`、`OUTPUT-TARGET`、`ALERT-CHANNEL`、`RETRY-POLICY`、`TIMEOUT`、`DRY-RUN`、`ROLLBACK-HINT`
- **事件级-递归**:`RECUR-TYPE`、`LUNAR-RULE`、`JIEQI`、`RESCHEDULE-RULE`
- **阶段级(VALARM 内)**:`STAGE-ID`、`STAGE-ACTION`、`OBJECTIVE-REF`/`OBJECTIVE`、`OUTPUT-CHANNEL`/`OUTPUT-TARGET`(覆盖)、`EXECUTION-MODE`(覆盖)

## 附录 B. 示例 (Examples)

| 文件 | 说明 |
|---|---|
| `examples/before.ics` | 原始展开版(2 事件,单触发,目标内联) |
| `examples/after.ics` | 模板 DRY 等价重写,与 `before.ics` 逐字等价 |
| `examples/multi-stage.ics` | 多阶段 `VALARM` + 输出渠道 + 执行模式 + 递归(产品发布 T−14 → T+1) |
| `tools/build_examples.py` | 生成上述示例并执行等价性回归(`after` 展开 == `before` 目标) |

## 附录 C. 变更历史 (Change Log)

- **0.2**(2026-05-29):新增多阶段 `VALARM` 触发、`TRIGGER-TYPE`、递归(`RECUR-TYPE`/农历/节气/工作日顺延)、输入输出与可观测属性族、`URGENCY`、标准化执行模式、安全考量章节、与 JSCalendar 的关系;修正示例的 emoji/标点/折行等价性;文档形式升级为规范标准。
- **0.1**:首版,定义 `PROMPT-TEMPLATE` 与 `OBJECTIVE-REF`、单触发、兼容性矩阵。

## 附录 D. 未决问题 (Open Issues)

- `STAGE-ACTION` 是否冻结为闭合枚举。
- `TRIGGER-CONDITION` 表达式文法的标准化。
- 超出时间顺序的阶段依赖(任务链)是否纳入规范。
- 是否提供官方 JSCalendar 导出。
- 与 Floatboat 内部 schema 命名的最终对齐。
