# Floatboat iCalendar Automation Extension Specification

> Languages / 语言: **English** · [简体中文](./SPEC.zh-CN.md)
>
> This English version is the authoritative (**normative**) specification. The translation is provided for convenience; in case of any discrepancy, the English text governs.

| Field | Value |
|---|---|
| Document | `FB-ICAL-AUTO` |
| Specification version | 0.12 |
| Profile identifier | `calendar-event-extension` (`X-FLOATBOAT-PROFILE-VERSION:12`) |
| Document status | **Draft Standard** — not yet submitted for official Floatboat review |
| Date | 2026-06-08 |
| Base standards | RFC 5545 (iCalendar), RFC 9074 (VALARM Extensions) |
| Requirements input | Automation-task research (13 scenario and framework documents) |
| Language | English (authoritative); Chinese translation available |

---

## Abstract

This specification defines, on top of iCalendar [RFC5545], a set of extension properties prefixed with `X-FLOATBOAT-`, together with same-prefixed sub-properties carried inside the `VALARM` alarm component, to declare a standard calendar event (`VEVENT`) as one or more **tasks executed automatically by an AI Agent at specified moments**.

This specification uses only the extension point (`x-prop`) explicitly permitted by RFC 5545; it introduces no new top-level component. An ordinary calendar client **MAY** ignore all extension properties without affecting normal display of the event. The specification covers: reusable prompt templates and references, multi-stage (T−N / T+N) triggering bound to `VALARM`, non-time trigger conditions including Level 2 functions, stage dependency graphs, registered stage actions, an official JSCalendar projection, alignment with Floatboat's internal schema and export profiles, handling of recurring events (including lunar and solar-term dates), declaration of input and output channels, execution modes and observability, character encoding, and security considerations.

This specification establishes that a `.ics` file is an **export snapshot** of a server-side source of truth; extension properties **MAY** be lost after a `.ics` is edited or synchronized by a calendar client, and a conforming implementation **MUST NOT** rely on the round-trip integrity of extension properties to preserve critical state.

---

## Table of Contents

1. Introduction
2. Terminology and Conventions
3. Architecture
4. Conformance
5. Property Definitions
6. Multi-Stage Triggering
7. Recurrence
8. Templating and Expansion
9. Execution Semantics
10. Encoding
11. Security Considerations
12. Interoperability and Client Compatibility
13. Versioning and Migration
14. References
- Appendix A. Field Index
- Appendix B. Examples
- Appendix C. Change Log
- Appendix D. Future Work

---

## 1. Introduction

### 1.1 Background and Motivation

iCalendar [RFC5545] is the de facto standard for exchanging calendar data, but it only describes "when something happens", not "what should be done automatically when it does". In AI-Agent scenarios, a large class of tasks is naturally driven by dates or events (sports fixtures, holidays, statutory deadlines, project milestones, major life events). Their common structure is:

```
a specific date / event  →  count back into T−N / T+N stages  →  per-stage deliverables  →  push channels
```

This specification provides a **declarative, standards-legal, client-compatible** representation for that structure, making a calendar event a portable carrier for an automation task.

### 1.2 Scope

This specification defines:

- the syntax, semantics, location, and cardinality of the extension properties;
- how multi-stage triggers bind to `VALARM`;
- the Level 1 expression grammar and Level 2 functions for non-time trigger conditions;
- the core registry of stage action tokens;
- the official JSCalendar projection for implementations that exchange JSON;
- the export profile boundary between public snapshots and trusted extended feeds;
- the template declaration and expansion algorithm;
- recommendations for handling recurring (including non-Gregorian) events;
- encoding, security, and interoperability requirements.

This specification does **not** define: the Agent engine's internal implementation, task-scheduling algorithms, credential management, or the transport protocol of any particular push channel. These are implementation details left to the consumer.

### 1.3 Design Principles

P1. **Standards-legal**: use only the `x-prop` extension point permitted by RFC 5545; invent no top-level component.
P2. **Lossless presentation**: when a general calendar client ignores all extension properties, event display **MUST** be unaffected.
P3. **Separation of concerns**: presentation, automation metadata, and the source of truth are kept in three layers (Section 3).
P4. **DRY**: repeated prompts are declared once as a template and reused by reference with parameters.
P5. **Security first**: a `.ics` is an exportable snapshot and **MUST NOT** carry secrets, credentials, personally identifiable information, or runtime state (Section 11).

---

## 2. Terminology and Conventions

### 2.1 Requirements Notation

The key words **MUST**, **MUST NOT**, **REQUIRED**, **SHALL**, **SHALL NOT**, **SHOULD**, **SHOULD NOT**, **RECOMMENDED**, **MAY**, and **OPTIONAL** in this document are to be interpreted as described in BCP 14 [RFC2119] [RFC8174] when, and only when, they appear in all capitals, as shown here. In the Chinese translation these keywords remain in English and are authoritative in that form.

### 2.2 Definitions

- **Producer**: the party that generates a `.ics` conforming to this specification (typically the Floatboat server-side exporter).
- **Consumer / Engine**: the party that parses the extension properties and actually executes the automation tasks.
- **Source of Truth**: the server-side store that holds the authoritative task configuration, credentials, and runtime state.
- **Presentation layer / Automation layer / Source of truth**: see the three-layer data model in Section 3.1.
- **Stage**: a single unit of automatic execution, with a definite trigger offset (T−N / T+N) relative to an event anchor; in this specification a stage is bound to one `VALARM` (Section 6).
- **Template**: a reusable prompt text, declared at the calendar-component level, that contains placeholders.
- **Reference**: an instantiation of a template at the event level or stage level, carrying variable values.
- **Objective**: the natural-language task description handed to the Agent for a stage (or the whole event); it may be produced by expanding a template or given inline.
- **Placeholder**: a marker of the form `{{name}}` (template variable) or `{{VAR_NAME}}` (server-injected variable).

### 2.3 Namespace and Prefix

- Every extension property defined by this specification **MUST** be prefixed with `X-FLOATBOAT-`.
- Stage-level sub-properties **MUST** appear only inside a `VALARM` component within a `VEVENT` (Section 6).
- A producer **MUST NOT** use this prefix to carry semantics not defined in this specification or a later version of it, unless it is marked as a vendor-private experimental field using the second-level prefix `X-FLOATBOAT-X-`.
- A consumer that encounters an unrecognized `X-FLOATBOAT-*` property **SHOULD** ignore it and continue processing (forward compatibility).

### 2.4 Referenced Base Components

This specification reuses the following standard iCalendar elements, whose syntax and semantics are governed by the base standards: `VCALENDAR`, `VEVENT`, `VALARM`, `UID`, `DTSTART`, `DTEND`, `SUMMARY`, `DESCRIPTION`, `LOCATION`, `RRULE`, `RDATE`, `EXDATE`, `TRIGGER`, `ACTION`, `RELATED-TO`.

---

## 3. Architecture

### 3.1 Three-Layer Data Model

A deployment conforming to this specification **MUST** conceptually distinguish the following three layers:

| Layer | Carrier | Reader | Persistence |
|---|---|---|---|
| Presentation | Standard iCal properties: `SUMMARY` / `DTSTART` / `DESCRIPTION` / `VALARM` | Humans and calendar clients | Authoritative; **MUST** remain intact |
| Automation | `X-FLOATBOAT-*` properties (event-level and alarm-level) | Consumer / engine | Non-authoritative; **MAY** be stripped by clients |
| Source of Truth | Server-side store: credentials, runtime state, history | Engine | Sole authority |

Normative constraints:

- A producer **MUST** ensure that, even if the automation layer is removed entirely, the presentation layer still constitutes a legal and semantically complete iCalendar object.
- A consumer **MUST NOT** keep "must-not-lose" state (e.g., execution history, credentials, last-run time) only in the automation layer; such data **MUST** be authoritative in the source of truth.
- When a `.ics` that has been edited/synced by a client flows back missing the automation layer, the consumer **SHOULD** re-bind the task configuration from the source of truth using the event `UID` (Section 13).

### 3.2 Unified Automation-Task Model

An automation event **MAY** be composed of the following elements; of these, "explicit trigger" and "push output" are necessary conditions for an executable task:

1. **Structured input** — `X-FLOATBOAT-INPUT-SOURCE` / `-INPUT-URI` (Section 5.2.5).
2. **Explicit trigger** — time triggers are expressed as multi-stage `VALARM`s (Section 6); non-time triggers via `X-FLOATBOAT-TRIGGER-TYPE` / `-TRIGGER-CONDITION`; recurrence via `RRULE` and `X-FLOATBOAT-RECUR-TYPE` (Section 7).
3. **Push output** — `X-FLOATBOAT-OUTPUT-CHANNEL` / `-OUTPUT-TARGET`, with failure alerts carried separately by `-ALERT-CHANNEL` (Section 5.2.5).
4. **Optional task chain** — stage-level dependencies declared by `X-FLOATBOAT-STAGE-DEPENDS-ON` and `X-FLOATBOAT-DEPENDENCY-POLICY` (Sections 5.3, 6.4).

---

## 4. Conformance

### 4.1 Conforming Producer

A conforming producer **MUST**:

- emit a valid RFC 5545 document satisfying P2 (lossless presentation);
- declare `X-FLOATBOAT-EXPORT-SCHEMA` and `X-FLOATBOAT-PROFILE-VERSION` on the `VCALENDAR`;
- obey the syntax, cardinality, and encoding requirements of this specification for every `X-FLOATBOAT-*` property (Sections 5, 10);
- write none of the content prohibited by Section 11 into any `X-FLOATBOAT-*` property;
- for any `VEVENT` it exports as an executable automation task, emit both an explicit trigger and at least one push-output channel (Section 3.2). An explicit trigger is a `VALARM` stage (Section 6), a non-time `X-FLOATBOAT-TRIGGER-TYPE` with `-TRIGGER-CONDITION` (Section 5.2.4), or a legacy single trigger (Section 5.2.4); the push channel is `X-FLOATBOAT-OUTPUT-CHANNEL`. A `VEVENT` that omits either is a presentation-only or non-executable event and is not subject to this requirement.

### 4.2 Conforming Consumer

A conforming consumer **MUST**:

- correctly handle line unfolding, character un-escaping, and property-specific structured parsing (Section 10) before interpreting any property value;
- implement the template-expansion algorithm of Section 8.2;
- obey the execution-mode semantics of Section 9, in particular the rule that `standard` mode does not by itself grant side-effecting authority;
- ignore `X-FLOATBOAT-*` properties it does not recognize without aborting processing (Section 4.3).

### 4.3 Extensibility and Unknown Fields

The property set of this specification **MAY** be extended in later versions. A consumer **MUST** ignore unknown `X-FLOATBOAT-*` properties; a producer **MUST NOT** assume that a consumer recognizes fields above its `PROFILE-VERSION`.

---

## 5. Property Definitions

This section is the normative core. Each property states: location and cardinality, value, rules, and an example. Unless stated otherwise, all text values obey the escaping and folding rules of Section 10.

### 5.1 Calendar-Component Properties

Placed inside `VCALENDAR`, outside any `VEVENT`.

**`X-FLOATBOAT-EXPORT-SCHEMA`**
- Location / cardinality: `VCALENDAR`, **1** (required of a conforming producer).
- Value: the fixed string `calendar-event-extension`.
- Rule: identifies the calendar as using the profile defined by this specification.

**`X-FLOATBOAT-PROFILE-VERSION`**
- Location / cardinality: `VCALENDAR`, **1**.
- Value: a positive integer. The value for this specification is `12`.
- Rule: a consumer **MUST** use it to determine the available field set; on encountering a higher version it **SHOULD** degrade per Section 4.3.

**`X-FLOATBOAT-EXPORT-PROFILE`**
- Location / cardinality: `VCALENDAR`, **0..1**; profile-version 12 producers **SHOULD** emit it.
- Value: `public-snapshot` | `trusted-extended-feed`.
- Rule: declares which export profile from Section 5.2.1 was used. If omitted, a consumer **MUST** treat the file as an unknown-profile snapshot and **MUST NOT** assume trusted-feed privileges from the presence of opaque identity fields.

**`X-FLOATBOAT-PROMPT-TEMPLATE`**
- Location / cardinality: `VCALENDAR`, **0..n** (distinguished by `ID`).
- Parameters: `ID` (**REQUIRED**, unique template identifier, kebab-case recommended); `VERSION` (**RECOMMENDED**, positive integer); `LANG` (**OPTIONAL**, BCP 47 [RFC5646] language tag).
- Value: the prompt body, which **MAY** contain placeholders of the form `{{name}}`; variable names are recommended to be snake_case.
- Rule: multiple versions of the same `ID` **MAY** coexist, distinguished by `VERSION`. Each `(ID, VERSION)` pair **MUST** resolve to exactly one template body; a producer **MUST NOT** emit two `PROMPT-TEMPLATE`s with the same `(ID, VERSION)`. `LANG` is presentation/annotation metadata only and is **NOT** a selection key; multilingual variants of the same prompt **MUST** use distinct template `ID`s (there is no language selector in `OBJECTIVE-REF`). Templates are consumed by the reference-and-expansion mechanism of Section 8.
- Note (informative): `ID`, `VERSION`, and `LANG` are profile-defined property parameters, not parameters registered with IANA. Per RFC 5545 §3.2 a vendor-specific parameter is normally given an `X-` prefix, so a strict RFC 5545 validator **MAY** flag these unprefixed names; this is expected. Consumers conforming to this specification recognize them by their profile definitions, and the names are retained unprefixed for stability and backward compatibility.

### 5.2 Event-Component Properties

Placed inside `VEVENT`.

#### 5.2.1 Identity and Context Properties

The following properties align the `.ics` automation layer with Floatboat's internal `CalendarEvent` and `AutomationProfile` identifiers. They are opaque identifiers, not user-facing labels. Each has cardinality `VEVENT` **0..1**.

| Property | Internal counterpart | Export policy |
|---|---|---|
| `X-FLOATBOAT-PROVIDER-KIND` | `CalendarEvent.providerKind` | **MAY** appear in public snapshots and trusted feeds. Known values include `floatboat_calendar`, `system_calendar`, `google_calendar`, `microsoft_calendar`, `caldav`, `lark_calendar`, `notion_calendar`, `floatboat_ics_subscription`, and `external_ics_subscription`. |
| `X-FLOATBOAT-EVENT-ID` | `CalendarEvent.id` | Trusted feeds **MAY** emit it; public user-download snapshots **SHOULD NOT** emit it. |
| `X-FLOATBOAT-BINDING-ID` | `AutomationProfile.bindingId` | Trusted feeds **MAY** emit it; public user-download snapshots **SHOULD NOT** emit it. |
| `X-FLOATBOAT-TASK-ID` | `AutomationProfile.taskId` / `TaskTemplate.taskId` | Trusted feeds **MAY** emit it; public user-download snapshots **SHOULD NOT** emit it. |
| `X-FLOATBOAT-WORKSPACE-ID` | `AutomationProfile.workspaceId` | Trusted feeds **MAY** emit it; public snapshots **MUST NOT** emit it unless the user has explicitly chosen to export tenant context. |
| `X-FLOATBOAT-WORKSPACE-NAME` | `AutomationProfile.workspaceName` | Trusted feeds **MAY** emit it; public snapshots **MUST NOT** emit it unless the user has explicitly chosen to export tenant context. |

Export profiles:

- **Public snapshot**: a user-downloadable or shareable `.ics`. It preserves normal calendar presentation and safe declarative automation fields, but omits internal IDs, workspace context, and runtime state.
- **Trusted extended feed**: a Floatboat-controlled feed or explicitly trusted partner channel. It **MAY** carry opaque identifiers needed for dedupe, re-binding, and subscription ingestion.

A conforming consumer **MUST NOT** require identity/context properties to execute a public snapshot. When identity fields are absent, it **SHOULD** reconcile using `UID` plus the server-side source of truth.

#### 5.2.2 Core Control Properties

**`X-FLOATBOAT-EXECUTION-MODE`**
- Location / cardinality: `VEVENT` **0..1**; **MAY** also appear in a `VALARM` to override a single stage.
- Value: `readonly` | `standard` (semantics in Section 9.1).
- Rule: if omitted, a consumer **MUST** assume `readonly`. These tokens align with Floatboat's internal `AutomationTaskExecutionMode`. Fine-grained autonomy is controlled by the source-of-truth trust policy and action capabilities, not by `.ics` alone.
- Legacy compatibility: consumers **SHOULD** accept `READONLY` as `readonly`, and `ASSIST` or `AUTONOMOUS` as `standard`; producers targeting profile version 8 or later, when they emit this property, **MUST** use the lowercase canonical tokens.
- Example: `X-FLOATBOAT-EXECUTION-MODE:standard`

**`X-FLOATBOAT-AUTOMATION-STATUS`**
- Location / cardinality: `VEVENT` **0..1**.
- Value: `active` | `paused` | `archived`.
- Rule: if omitted, a consumer **MUST** assume `active`. When the value is not `active`, a consumer **MUST NOT** fire any stage.

**`X-FLOATBOAT-URGENCY`**
- Location / cardinality: `VEVENT` **0..1**.
- Value: `hard` | `soft`.
- Rule: if omitted, assume `soft`. `hard` indicates that a miss has irreversible consequences (e.g. statutory penalties); a consumer **SHOULD** enforce `RETRY-POLICY` and `ALERT-CHANNEL` for `hard` events.

#### 5.2.3 Objective Declaration

**`X-FLOATBOAT-OBJECTIVE-REF`**
- Location / cardinality: `VEVENT` **0..1**; **MAY** also appear in a `VALARM` (stage objective, see 5.3).
- Parameters: `TEMPLATE` (**REQUIRED**, the `ID` of the referenced template); `VERSION` (**OPTIONAL**, the expected template version).
- Value: variable assignments of the form `key1=value1,key2=value2` (encoding in Section 10.3).
- Rule: if `VERSION` is declared and does not match an existing template, a consumer **MUST** choose one of reject / degrade / warn and **SHOULD** log it. Expansion is defined in Section 8.2.

**`X-FLOATBOAT-AUTOMATION-OBJECTIVE`** (legacy)
- Location / cardinality: `VEVENT` **0..1**.
- Value: the fully expanded objective text.
- Rule: retained for v0.1 compatibility. When both `OBJECTIVE-REF` and this property exist in the same component, a consumer **MUST** treat `OBJECTIVE-REF` as authoritative and this property as a derived cache. New producers **SHOULD** use `OBJECTIVE-REF`.

#### 5.2.4 Trigger Properties

Time triggers **MUST** be expressed with the multi-stage `VALARM` of Section 6. The following properties are for **non-time** triggers:

**`X-FLOATBOAT-TRIGGER-TYPE`**
- Location / cardinality: `VEVENT` **0..1**. Value: `TIME` (default) | `THRESHOLD` | `WEBHOOK` | `EVENT`.
- Rule: if omitted, assume `TIME`.

**`X-FLOATBOAT-TRIGGER-CONDITION`**
- Location / cardinality: `VEVENT` **0..1**. Value: a Level 1 or Level 2 condition expression (Sections 6.5, 6.6), e.g. `pm25 > 75 AND city == "Beijing"` or `AVG(pm25, PT1H) > 75`.
- Rule: **REQUIRED** when `TRIGGER-TYPE` is not `TIME`; the data source referenced by the expression **MUST** be declared via `INPUT-*`. A conforming producer **MUST** emit a syntactically valid condition for the profile version it declares. A consumer **MUST NOT** fire a non-time trigger whose condition is missing, invalid, or cannot be evaluated.

**Legacy single trigger**: `X-FLOATBOAT-AUTOMATION-TRIGGER-ANCHOR` (`start` | `end`), `X-FLOATBOAT-AUTOMATION-TRIGGER-OFFSET-SECONDS` (integer seconds, negative = before the anchor), and `X-FLOATBOAT-AUTOMATION-TRIGGER-AT` (integer Unix epoch milliseconds, absolute UTC instant). These are the single-stage compatibility representation. If `TRIGGER-AT` is present, a consumer **MUST** interpret the task as an absolute single-stage trigger; otherwise it **MUST** interpret `ANCHOR` + `OFFSET-SECONDS` equivalently as a single stage with a `TRIGGER;RELATED=<anchor>` offset (Section 6). New producers **SHOULD** use `VALARM` stages for time triggers.

#### 5.2.5 Input / Output / Observability Properties

All located in `VEVENT`, cardinality **0..1**; `OUTPUT-CHANNEL`, `EXECUTION-MODE`, etc. **MAY** be overridden per stage inside a `VALARM`.

| Property | Value / example | Rule |
|---|---|---|
| `X-FLOATBOAT-INPUT-SOURCE` | `RSS`/`API`/`WEBHOOK`/`EMAIL`/`FORM`/`SENSOR`/`FILE`/`NONE` | Input entry-point category |
| `X-FLOATBOAT-INPUT-URI` | `https://rsshub.app/.../{{USER_ID}}` | **MUST** be in placeholder form; **MUST NOT** contain secrets/signatures (Section 11) |
| `X-FLOATBOAT-OUTPUT-CHANNEL` | `FEISHU,BARK,NOTION` | Structured token list (Section 10.4), at least one channel |
| `X-FLOATBOAT-OUTPUT-TARGET` | `feishu://chat/{{CHAT_ID}}` | **OPTIONAL** placeholder-form hint for the **primary** (first) `OUTPUT-CHANNEL` token; when present **MUST** be in placeholder form. Targets for the remaining channels (and for `ALERT-CHANNEL`) are resolved per channel token in the source of truth; a consumer **MUST NOT** assume a single `OUTPUT-TARGET` applies to every channel in the list |
| `X-FLOATBOAT-ALERT-CHANNEL` | `BARK` | Dedicated failure-alert channel; **SHOULD** be separate from the business output channel |
| `X-FLOATBOAT-RETRY-POLICY` | `MAX=3;INTERVAL=5m;BACKOFF=exponential` | Structured retry policy; `;` inside the value **MUST** be escaped as `\;` per 10.1 |
| `X-FLOATBOAT-TIMEOUT` | `PT10M` | Single-execution timeout, ISO 8601 Duration |
| `X-FLOATBOAT-DRY-RUN` | `TRUE` / `FALSE` | Rehearsal mode; first launch of any newly authorized `standard` automation **SHOULD** be `TRUE` unless the source-of-truth policy has already approved live execution |
| `X-FLOATBOAT-ROLLBACK-HINT` | `NOTIFY_HUMAN` / `NOOP` / free text | Recovery guidance after failure |

#### 5.2.6 Recurrence Properties

| Property | Value | Rule |
|---|---|---|
| `X-FLOATBOAT-RECUR-TYPE` | `GREGORIAN`/`LUNAR`/`JIEQI`/`WORKDAY_ADJUSTED`/`ONCE` | Recurrence-semantics category; realization in Section 7 |
| `X-FLOATBOAT-LUNAR-RULE` | `MONTH=7;DAY=15;LEAP=false` | Lunar rule; `;` **MUST** be escaped |
| `X-FLOATBOAT-JIEQI` | `QINGMING`/`DONGZHI`/… | Solar-term identifier |
| `X-FLOATBOAT-RESCHEDULE-RULE` | `NEXT_WORKDAY`/`PREV_WORKDAY`/`NONE` | Shift policy when the date falls on a non-working day |

### 5.3 Alarm-Component Properties (Stages)

A `VALARM` that carries the following properties is called a **Floatboat Stage**. Besides the properties of this specification, such a `VALARM` **MUST** also satisfy RFC 5545's requirements for `VALARM` (at minimum `ACTION` and `TRIGGER`); its semantics are given in Section 6.

**`X-FLOATBOAT-STAGE-ID`**
- Location / cardinality: `VALARM` **1** (mandatory for any Floatboat stage).
- Value: a stable identifier unique within the enclosing `VEVENT`, e.g. `t-14`, `t+1`.
- Rule: a consumer **MUST** use it to identify stage identity (for idempotency, retry, and de-duplication), and **MUST NOT** rely on a stage's relative position in the file as its identity.

**`X-FLOATBOAT-STAGE-ACTION`**
- Location / cardinality: `VALARM` **0..1**.
- Value: a registered stage-action token (Section 9.3), or an experimental token matching `x-[a-z0-9][a-z0-9_-]*`.
- Rule: lets the consumer choose a deliverable shape. A producer targeting profile version 5 or later **MUST** use either a core registered token or an experimental `x-...` token. A consumer that does not recognize a valid token **SHOULD** handle it as a generic task and **SHOULD** log that the action was downgraded.

**`X-FLOATBOAT-STAGE-DEPENDS-ON`**
- Location / cardinality: `VALARM` **0..1**.
- Value: a structured token list (Section 10.4) of `X-FLOATBOAT-STAGE-ID` values within the same `VEVENT`, e.g. `t-14,t-3`.
- Rule: declares prerequisite stages. A producer **MUST** ensure every referenced stage exists in the same event and that the dependency graph is acyclic. A consumer **MUST** detect missing references and cycles before execution and **MUST NOT** fire an invalid dependent stage.

**`X-FLOATBOAT-DEPENDENCY-POLICY`**
- Location / cardinality: `VALARM` **0..1**.
- Value: `ALL_SUCCEEDED` | `ALL_FINISHED` | `ANY_SUCCEEDED`.
- Rule: applies only when `X-FLOATBOAT-STAGE-DEPENDS-ON` is present. If omitted, a consumer **MUST** assume `ALL_SUCCEEDED`. The policy semantics are defined in Section 6.4.

**Stage objective**: each stage **MUST** provide exactly one of `X-FLOATBOAT-OBJECTIVE-REF` (syntax as in 5.2.3) or `X-FLOATBOAT-OBJECTIVE` (inline text).

**Stage-level overrides**: `X-FLOATBOAT-OUTPUT-CHANNEL`, `X-FLOATBOAT-OUTPUT-TARGET`, and `X-FLOATBOAT-EXECUTION-MODE` **MAY** appear inside a `VALARM`, overriding the same-named event-level property for that stage only. Because `X-FLOATBOAT-OUTPUT-TARGET` is only an OPTIONAL hint for the primary channel (Section 5.2.5), a stage that overrides `X-FLOATBOAT-OUTPUT-CHANNEL` without also overriding `X-FLOATBOAT-OUTPUT-TARGET` does **not** inherit the event-level target as the literal target of its new primary channel; the consumer **MUST** resolve that stage's per-channel targets from the source of truth by channel token.

---

## 6. Multi-Stage Triggering

### 6.1 Dual-Track Binding (normative)

Time-driven automation is organized into stages. A conforming implementation **MUST** follow dual-track binding:

- **Track A (visible to humans / clients)**: each stage **MUST** be represented as a `VALARM` containing `ACTION:DISPLAY` and `TRIGGER`, and **SHOULD** contain a human-readable `DESCRIPTION`. This lets general clients display a reminder.
- **Track B (authoritative for the engine)**: a stage's machine-readable metadata is carried by the `X-FLOATBOAT-*` sub-properties inside the `VALARM`, which a consumer **MUST** treat as authoritative.

A consumer **MUST NOT** rely on the survival of a `VALARM` or its sub-properties after a round trip through a third-party client; the source of truth **MUST** hold the complete stage list (Section 3.1), and the stages in a `.ics` are regarded as its exported projection.

### 6.2 Offset and Anchor

- A stage's firing time **MUST** be expressed by the `VALARM`'s `TRIGGER`. A relative trigger **MUST** use the `RELATED=START` or `RELATED=END` parameter together with an ISO 8601 Duration value.
- A negative value means **before** the anchor (T−N); a positive value means **after** the anchor (T+N). Examples: `TRIGGER;RELATED=START:-P14D` (14 days before start), `TRIGGER;RELATED=START:P1D` (1 day after start), `TRIGGER;RELATED=START:PT0S` (at the anchor moment).
- An absolute trigger **MAY** use a `TRIGGER` in `VALUE=DATE-TIME` form.

### 6.3 Stage Identity and Linking

- Each stage `VALARM` **SHOULD** carry a `UID` (RFC 9074), to support stable references and acknowledgement (`ACKNOWLEDGED`) across synchronization.
- Stage execution order is primarily determined by the resolved instant of each `TRIGGER`; Section 6.4 adds an optional dependency graph that further constrains eligibility.

### 6.4 Stage Dependencies

A stage **MAY** depend on one or more other stages in the same `VEVENT`. Dependencies constrain execution eligibility; they do not replace the `TRIGGER`.

Normative rules:

- A consumer **MUST NOT** fire a dependent stage until both conditions are true: its `TRIGGER` instant has been reached, and its `X-FLOATBOAT-DEPENDENCY-POLICY` has been satisfied.
- If all dependencies are satisfied before the stage's trigger instant, the consumer **MUST** wait for the trigger instant.
- If the trigger instant is reached before dependencies are satisfied, the consumer **SHOULD** wait until dependencies settle, subject to timeout and retry policy.
- Dependency runtime state (success, failure, skipped, result references) **MUST** live in the source of truth, not in the `.ics` export.
- A consumer **SHOULD** include dependency status and result references in the downstream task context, but this specification does not define a result-payload transport format.

Policy semantics:

| Policy | Stage becomes eligible when |
|---|---|
| `ALL_SUCCEEDED` | every dependency reaches terminal success |
| `ALL_FINISHED` | every dependency reaches a terminal state (`success`, `failure`, or `skipped`) |
| `ANY_SUCCEEDED` | at least one dependency reaches terminal success; if all finish without success, the stage is blocked |

If a dependency policy cannot be satisfied, the consumer **MUST NOT** execute the dependent stage and **SHOULD** raise an alert through `X-FLOATBOAT-ALERT-CHANNEL`.

### 6.5 Non-Time Trigger Conditions

When `X-FLOATBOAT-TRIGGER-TYPE` is `THRESHOLD`, `WEBHOOK`, or `EVENT`, the event **MUST** carry `X-FLOATBOAT-TRIGGER-CONDITION`. Version 0.4 defines the following **Level 1** condition grammar. It is intentionally small so that producers and consumers can interoperate without embedding a general-purpose scripting language.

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

`ALPHA` and `DIGIT` in this grammar are ASCII letters and digits. Inside `quoted_string`, `\"` represents a literal quote and `\\` represents a literal backslash after iCalendar TEXT un-escaping.

Lexical rules (these govern both the Level 1 grammar above and the Level 2 grammar in Section 6.6): the condition value is tokenized left-to-right into the longest matching token at each position. SPACE (U+0020) and TAB (U+0009) between tokens are **OPTIONAL** and not significant; `pm25>75` and `pm25 > 75`, and `AVG(pm25,PT1H)` and `AVG(pm25, PT1H)`, are equivalent. Whitespace inside a `quoted_string` is significant and preserved verbatim. Adjacent tokens that would otherwise merge into a single token — e.g. two `identifier`s, or an `identifier` immediately followed by a keyword such as `AND` — **MUST** be separated by whitespace or by a delimiter (operator, `,`, or parenthesis); no other token separation is required.

Normative rules:

- Operators and keywords (`AND`, `OR`, `EXISTS`, `CONTAINS`) are case-sensitive and **MUST** be written exactly as shown.
- Identifiers **MUST NOT** be any reserved word: `AND`, `OR`, `EXISTS`, `CONTAINS`, `true`, or `false`.
- Parentheses **MAY** be used for grouping. Operator precedence is: parentheses, comparisons/existence, `AND`, then `OR`.
- `path` names a field in the structured input payload identified by `INPUT-*`; nested fields are addressed with dot notation.
- Numeric comparison operators (`>`, `<`, `>=`, `<=`) **MUST** be evaluated only on numeric values. If the path is missing or the value type is incompatible with the operator, the predicate evaluates to false and the consumer **SHOULD** log the mismatch.
- Equality operators (`==`, `!=`) compare values without implicit cross-type coercion. `CONTAINS` applies to strings or list-like values; if unsupported for the resolved type, it evaluates to false. The grammar provides no general `NOT` operator: negation beyond the `!=` inequality operator is intentionally unsupported in this version, and a producer **MUST NOT** rely on a negation keyword being recognized.
- A producer **MUST NOT** put secrets, signed URLs, PII, or raw webhook payloads in `TRIGGER-CONDITION`; the expression names fields, not confidential values.
- A consumer **MUST** treat the condition language as data, not executable code, and **MUST NOT** pass it to a shell, SQL engine, JavaScript evaluator, or other general execution engine.

Examples:

| Trigger type | Condition |
|---|---|
| `THRESHOLD` | `pm25 > 75 AND city == "Beijing"` |
| `WEBHOOK` | `event.type == "release.published" AND repository == "floatboat"` |
| `EVENT` | `EXISTS payload.order_id AND payload.status == "paid"` |

### 6.6 Level 2 Condition Functions

Version 0.7 extends Level 1 conditions with a small fixed set of functions. Functions are still declarative expressions; they are not scripting hooks.

Level 2 extends the grammar as follows:

```ebnf
primary        = comparison | existence | boolean_function | "(" , condition , ")" ;
comparison     = value_expr , operator , literal ;
value_expr     = path | window_function ;
window_function = function_name , "(" , path , "," , duration , ")" ;
boolean_function = "MATCHES" , "(" , path , "," , quoted_string , ")" ;
function_name  = "AVG" | "MIN" | "MAX" | "SUM" | "COUNT" | "DELTA" | "RATE" ;
duration       = ISO8601-DURATION ;
```

Function semantics:

| Function | Result |
|---|---|
| `AVG(path, duration)` | Arithmetic mean of numeric samples in the trailing window |
| `MIN(path, duration)` | Minimum numeric sample in the trailing window |
| `MAX(path, duration)` | Maximum numeric sample in the trailing window |
| `SUM(path, duration)` | Sum of numeric samples in the trailing window |
| `COUNT(path, duration)` | Count of samples in the trailing window |
| `DELTA(path, duration)` | Latest numeric value minus earliest numeric value in the trailing window |
| `RATE(path, duration)` | `DELTA(path, duration)` divided by the window duration in hours |
| `MATCHES(path, quoted_string)` | Boolean result of applying a regular expression to a string value |

Normative rules:

- Function names are case-sensitive and **MUST** be written exactly as registered.
- At Level 2, the function names `AVG`, `MIN`, `MAX`, `SUM`, `COUNT`, `DELTA`, `RATE`, and `MATCHES` are reserved words and **MUST NOT** be used as `path` identifiers, extending the reserved-word set in Section 6.5.
- Window functions operate over data made available by the declared `INPUT-*` source. If the implementation has no sample history for the requested window, the predicate **MUST** evaluate to false and **SHOULD** log the missing history.
- `duration` **MUST** be an ISO 8601 duration token such as `PT30M`, `PT1H`, or `P1D`; it **MUST NOT** be zero or negative.
- `AVG`, `MIN`, `MAX`, `SUM`, `COUNT`, `DELTA`, and `RATE` **MUST** be used only in comparisons. `MATCHES` is a boolean primary expression.
- `MATCHES` **MUST** use an implementation-safe regular-expression engine with bounded runtime; if the pattern is invalid or exceeds implementation limits, the predicate evaluates to false and **SHOULD** raise an alert for `hard` urgency events.
- A consumer that supports only Level 1 **MUST NOT** execute a non-time trigger containing Level 2 functions; it **SHOULD** report the unsupported condition level.

Example:

```text
AVG(pm25, PT1H) > 75 AND DELTA(pm25, PT30M) > 10 AND MATCHES(city, "^Bei")
```

---

## 7. Recurrence

### 7.1 Gregorian Recurrence

Gregorian cycles **MUST** be expressed with native `RRULE` / `RDATE` / `EXDATE`, and **SHOULD** set `X-FLOATBOAT-RECUR-TYPE:GREGORIAN`.

### 7.2 Lunar and Solar-Term Dates

iCalendar has no concept of lunar or solar-term dates. For lunar or solar-term recurrence:

- a producer **MUST** **pre-compute** the concrete Gregorian dates within a bounded horizon and materialize them as `RDATE;VALUE=DATE:…`, so that all clients can display them;
- a producer **SHOULD** retain `X-FLOATBOAT-LUNAR-RULE` or `X-FLOATBOAT-JIEQI` for later re-expansion;
- a producer **MAY** attach RFC 7529 `RSCALE` as a semantic annotation, but **MUST NOT** rely on clients expanding it (support is extremely low).

### 7.3 Working-Day Adjustment

`RRULE` has no holiday awareness. For an event that "shifts when it falls on a non-working day", a producer **MUST** materialize the resolved dates with `RDATE`/`EXDATE` after pre-computation, or the consumer computes them at trigger time per `X-FLOATBOAT-RESCHEDULE-RULE`.

### 7.4 Re-computation Responsibility

For `LUNAR` / `JIEQI` / `WORKDAY_ADJUSTED` events, a producer **SHOULD** periodically re-expand and re-export the `.ics` to extend the pre-computation window. This re-computation is a server-side responsibility and is not borne by the calendar client.

---

## 8. Templating and Expansion

### 8.1 Declaration and Reference

A template is declared at the calendar-component level by `X-FLOATBOAT-PROMPT-TEMPLATE` (Section 5.1) and referenced at the event or stage level by `X-FLOATBOAT-OBJECTIVE-REF` (Section 5.2.3). The template mechanism is **pure string substitution** and **MUST NOT** contain conditionals, loops, or macros.

### 8.2 Expansion Algorithm (normative)

A consumer **MUST** obtain the final objective text, before firing a task, by the following steps:

1. Parse the `VCALENDAR` per RFC 5545: first unfold lines (Section 10.2), then un-escape TEXT values (Section 10.1).
2. Collect all `X-FLOATBOAT-PROMPT-TEMPLATE`s, index them by `(ID, VERSION)`, recording the body (and `LANG` as annotation only). If two templates share the same `(ID, VERSION)`, a consumer **MUST** treat the index as ambiguous and report an error; `LANG` **MUST NOT** be used to disambiguate.
3. For each objective-bearing point (the event-level objective, and each stage `VALARM`):
   a. If `X-FLOATBOAT-OBJECTIVE-REF` is present:
      i. Take the template body for its `TEMPLATE`; if `VERSION` is declared and does not match the index, handle per the rule in 5.2.3.
      ii. Parse the reference value into an ordered list of `key=value` pairs (split on unescaped `,`, then on the first `=`), and decode per Section 10.3.
      iii. For each `{{key}}` placeholder in the template body, perform a global literal substitution with the corresponding value.
   b. Else if an inline objective is present (stage `X-FLOATBOAT-OBJECTIVE` or event `X-FLOATBOAT-AUTOMATION-OBJECTIVE`): use it verbatim.
   c. Else: the bearing point has no objective, and a consumer **MUST** treat it as having no task (skip or error per policy).
4. If any unresolved `{{…}}` placeholder remains after expansion, a consumer **MUST** report it as an error and **SHOULD NOT** execute the task with unresolved placeholders.
5. Inject the final objective, together with the trigger offset, input, output channels, and execution mode, into the task context.

### 8.3 Version Matching

A reference **MAY** lock a template version via `VERSION`. When a producer changes a template's semantics it **SHOULD** increment `VERSION`; renaming a placeholder is a breaking change and **SHOULD** use a new template `ID` rather than an in-place rename (Section 13).

---

## 9. Execution Semantics

### 9.1 Execution Modes

| Mode | Semantics | Side effects |
|---|---|---|
| `readonly` | Reads data and produces reports/summaries only; executes directly | No write side effects |
| `standard` | May prepare drafts or perform actions permitted by the source-of-truth trust policy | Only actions explicitly authorized outside the `.ics` snapshot |

Gating requirements:

- When `EXECUTION-MODE` is omitted, a consumer **MUST** execute as `readonly`.
- `standard` is not a capability grant. A consumer **MUST** check the source-of-truth trust policy and action capability set before any side-effecting operation.
- When a conforming v0.12 producer emits this property, it **MUST** use lowercase `readonly` or `standard`; per Section 12.3 a `public-snapshot` producer omits it entirely and consumers then default to `readonly`. Consumers **SHOULD** accept legacy `READONLY`, `ASSIST`, and `AUTONOMOUS` tokens as described in Section 5.2.2.
- A stage-level `EXECUTION-MODE` overrides the event level and applies to that stage only.

### 9.2 Observability and Recoverability

- A consumer **SHOULD** send failure alerts via `X-FLOATBOAT-ALERT-CHANNEL`, and this channel **SHOULD** be independent of the business output channel, to avoid silent failures caused by an outage of the primary channel.
- A consumer **SHOULD** honor `X-FLOATBOAT-RETRY-POLICY` and `X-FLOATBOAT-TIMEOUT`; after exhausting retries it **MUST** raise an alert rather than fail silently.
- When `X-FLOATBOAT-DRY-RUN:TRUE`, a consumer **MUST NOT** produce any externally visible side effect and produces only a rehearsal result.

### 9.3 Stage Action Registry

`X-FLOATBOAT-STAGE-ACTION` describes the expected deliverable shape of a stage. Version 0.5 defines the following core registry:

| Token | Intended deliverable | Side-effect expectation |
|---|---|---|
| `checklist` | A list of concrete checks, owners, status fields, and blocking items | Usually `standard` or `readonly` |
| `comparison_table` | A structured comparison across options, vendors, teams, or metrics | Usually `readonly` |
| `draft_content` | Draft text for human review, such as posts, email, notes, or release copy | Usually `standard` |
| `reminder` | A concise reminder or confirmation prompt | Usually `readonly` |
| `report` | A summarized report, metric review, or investigation result | Usually `readonly` |
| `scrape` | Collection and normalization of external information | Usually `readonly`; **MUST** respect Section 11 |
| `purchase_order` | A purchase or procurement request prepared for approval or execution | `standard`, with source-of-truth authorization required before external side effects |

Normative rules:

- Core registry tokens are stable. A later version **MUST NOT** change the semantics of an existing token incompatibly.
- A producer **SHOULD** choose the most specific core token that fits the deliverable. If none fits, it **MAY** emit an experimental action token beginning with `x-`.
- Experimental tokens are not interoperable. A consumer **MAY** execute them as generic tasks, but **MUST NOT** infer side-effect permission from the token name.
- `STAGE-ACTION` does not grant authority. Execution authority is determined by `X-FLOATBOAT-EXECUTION-MODE`, `DRY-RUN`, retry policy, and the source-of-truth authorization model.

---

## 10. Encoding

### 10.1 Character Escaping

Text values of `X-FLOATBOAT-*` are escaped per the TEXT rules of RFC 5545 §3.3.11:

| Original character | Escaped as |
|---|---|
| `\` (backslash) | `\\` |
| `,` (ASCII comma) | `\,` |
| `;` (ASCII semicolon) | `\;` |
| newline | `\n` (the two literal characters) |

Note: full-width punctuation (`，` `；` `。`) are ordinary characters and **MUST NOT** be escaped. A producer **SHOULD** use the same punctuation in the template body as in the original objective; otherwise the expanded result will not match the original. Exceptions are given in Section 10.3 (`OBJECTIVE-REF`) and Section 10.4 (structured token lists), where delimiters are structural.

### 10.2 Line Folding

- A content line whose UTF-8 length exceeds 75 octets **MUST** be folded.
- Folding **MUST** insert a CRLF at a suitable point in the content line and begin the continuation line with a single SPACE or TAB; unfolding removes that "CRLF + whitespace" sequence.
- Folding **MUST NOT** split a multi-octet UTF-8 sequence; the fold point **MUST** fall on a Unicode code-point boundary.
- Chinese characters are three octets each, so the limit is reached after about 25 characters.

### 10.3 Reference-Value Encoding (mini-format)

The value of `X-FLOATBOAT-OBJECTIVE-REF` uses the `key=value(,key=value)*` mini-format, in which `,` and `=` are **structural delimiters** written as literal characters (the comma-escaping of 10.1 is not applied to them). If a `value` itself needs to contain a literal `,`, `=`, or `;`, a producer **MUST** percent-encode it per RFC 3986 (`%2C` / `%3D` / `%3B`), and a consumer **MUST** decode it after parsing in step 8.2.

In other structured values that use `;` as an internal delimiter (such as `RETRY-POLICY`, `LUNAR-RULE`), the `;` is an ordinary TEXT character and **MUST** be escaped as `\;` per 10.1.

### 10.4 Structured Token Lists

Some properties define a comma-separated list of short tokens rather than a free-form TEXT value. In this version, this applies to `X-FLOATBOAT-OUTPUT-CHANNEL` and `X-FLOATBOAT-STAGE-DEPENDS-ON`.

For those properties:

- the comma is a structural delimiter and **MUST** be written as a literal `,`, not as `\,`;
- tokens **MUST** be non-empty after trimming optional surrounding whitespace;
- tokens **SHOULD** use stable ASCII identifiers (`A-Z`, `a-z`, `0-9`, `_`, `-`, `+`, `.`);
- if a future token value needs a literal `,`, `=`, or `;`, a producer **MUST** percent-encode it per RFC 3986 and the consumer **MUST** decode it after splitting.

A consumer **MUST** apply property-specific structured parsing after line unfolding and before treating the value as generic RFC 5545 TEXT.

---

## 11. Security Considerations

A `.ics` file is frequently exported, shared via email/links, cached or indexed by third-party services, and backed up with the device. Therefore:

The following content **MUST NOT** appear in any `X-FLOATBOAT-*` property:

| Category | Example | Correct approach |
|---|---|---|
| Keys / tokens / secrets | Bot Token, Device Key, PAT, Bearer | Store in a server-side credential vault; the `.ics` holds only a variable name |
| Webhook URLs containing signatures | `https://hooks.example.com/x/y/z` | `OUTPUT-TARGET:webhook://{{HOOK_ID}}` |
| Personally identifiable information (PII) | Phone number, ID number, plaintext email | Placeholder `{{USER_PHONE}}`, real value on the server |
| Runtime state | Last-run time, error stack, execution history | Store in the source of truth; do not write back to the `.ics` |
| Environment / intranet configuration | DB connection string, intranet address | Server-side configuration |

Additional requirements:

- `INPUT-URI`, `OUTPUT-TARGET`, etc. **MUST** use the `{{VAR_NAME}}` placeholder form; the real values are injected by the consumer on the server. Profile-version 12 producers **MUST** include at least one uppercase placeholder matching `{{[A-Z][A-Z0-9_]*}}` in each `X-FLOATBOAT-INPUT-URI` and `X-FLOATBOAT-OUTPUT-TARGET`.
- `X-FLOATBOAT-INPUT-URI` and `X-FLOATBOAT-OUTPUT-TARGET` **MUST NOT** contain secret-like query parameters such as `token=`, `access_token=`, `api_key=`, `key=`, `secret=`, `sig=`, `signature=`, `auth=`, `bearer=`, or `password=`.
- `X-FLOATBOAT-OUTPUT-TARGET` **MUST NOT** expose a raw HTTP(S) hook/webhook URL. A producer **SHOULD** use a symbolic target such as `webhook://{{HOOK_ID}}` and resolve it in the source of truth.
- A consumer **MUST NOT** trust the automation layer in a `.ics` to be complete or untampered; critical configuration **MUST** be authoritative in the source of truth and **SHOULD** be re-bound by event `UID` (Sections 3.1, 13).
- Because `standard` mode can reach actions with externally visible side effects, a consumer **MUST** apply the gating of Section 9.1 and **SHOULD** require out-of-band authorization before first live execution.

---

## 12. Interoperability and Client Compatibility

### 12.1 Survival of Extension Properties and Custom VALARMs (informative)

| Client | Read-only import | After user edit & save | CalDAV round trip | Multiple VALARMs | X-prop inside VALARM |
|---|---|---|---|---|---|
| Apple Calendar | Mostly retained | Usually retained | Survives if server unchanged | Supported | Mostly retained |
| Google Calendar | Easily drops non-standard X-prop | High chance of loss | Does not retain non-standard X-prop | May truncate | Dropped |
| Outlook (Win/365) | Version-dependent | Dropped on export | No native CalDAV | Only the first is honored | Dropped |
| Thunderbird | Generally retained | Risk of loss | Known VALARM sync defects | Supported | Not guaranteed |
| Fastmail | Stored verbatim | Depends on client write-back | Passed through by server | Supported | Passed through |

Conclusion: extension properties survive a read-only import reasonably well, but reliability is low after "edit & save" and after a CalDAV round trip via Google/Outlook. This is the direct rationale for Section 3.1 (source of truth on the server, re-bind by `UID`) and Section 6.1 (the engine does not depend on VALARM survival).

### 12.2 Official JSCalendar Projection

JSCalendar [RFC8984] is the JSON representation of iCalendar. Starting in version 0.6, this specification defines an official Floatboat projection for implementations that need to exchange the same automation event as JSON.

The JSCalendar projection is a **companion export format**, not a replacement for the `.ics` profile. A producer that emits the JSCalendar projection **MUST**:

- emit a JSCalendar `Event` object for each automation `VEVENT`;
- map ordinary presentation fields (`UID`, `SUMMARY`, `DESCRIPTION`, `DTSTART`, `DTEND`) to their JSCalendar equivalents;
- place all Floatboat automation metadata under a single extension object named `x-floatboat`;
- set `x-floatboat.exportSchema` to `calendar-event-extension`;
- set `x-floatboat.profileVersion` to the same integer value as `X-FLOATBOAT-PROFILE-VERSION`;
- set `x-floatboat.exportProfile` to the same profile boundary as the corresponding `.ics` export;
- preserve the source-of-truth rule of Section 3.1: the JSON projection **MUST NOT** contain secrets, credentials, PII, or runtime state.

Recommended mapping:

| iCalendar / Floatboat source | JSCalendar projection |
|---|---|
| `VEVENT.UID` | `uid` |
| `SUMMARY` | `title` |
| `DESCRIPTION` | `description` |
| `DTSTART` + `DTEND` | `start`, `timeZone`, `duration` |
| `X-FLOATBOAT-EXPORT-SCHEMA` | `x-floatboat.exportSchema` |
| `X-FLOATBOAT-PROFILE-VERSION` | `x-floatboat.profileVersion` |
| `X-FLOATBOAT-EXPORT-PROFILE` | `x-floatboat.exportProfile` |
| Identity/context properties | `x-floatboat.providerKind`, `eventId`, `bindingId`, `taskId`, `workspace.id`, `workspace.name` |
| Control properties | `x-floatboat.automationStatus`, `executionMode`, `urgency` |
| Input properties | `x-floatboat.input.source`, `input.uri` |
| Output properties | `x-floatboat.output.channels`, `output.target`, `output.alertChannel` |
| Retry / timeout / dry-run | `x-floatboat.retryPolicy`, `timeout`, `dryRun` |
| `PROMPT-TEMPLATE` | `x-floatboat.promptTemplates[]` |
| Each Floatboat stage `VALARM` | `x-floatboat.stages[]` |
| Stage `TRIGGER` | `stages[].trigger` as a JSCalendar trigger object |
| `STAGE-DEPENDS-ON` / `DEPENDENCY-POLICY` | `stages[].dependsOn[]` / `dependencyPolicy` |

For stage trigger objects, a relative iCalendar `TRIGGER;RELATED=START:-P14D` **SHOULD** be projected as:

```json
{
  "@type": "OffsetTrigger",
  "relativeTo": "start",
  "offset": "-P14D"
}
```

Normative constraints:

- The order of `x-floatboat.stages[]` **SHOULD** follow resolved trigger time, but consumers **MUST** use `stages[].id` rather than array position as stage identity.
- `stages[].id` **MUST** equal the source `X-FLOATBOAT-STAGE-ID`.
- `stages[].dependsOn[]` **MUST** use stage IDs, not JSCalendar array indexes or alert IDs.
- The JSCalendar projection **MAY** include native JSCalendar `alerts`, but Floatboat stage semantics are authoritative in `x-floatboat.stages[]`.
- A consumer that reads both `.ics` and JSCalendar projections for the same event **SHOULD** treat the source of truth as authoritative and use `UID` plus Floatboat IDs to reconcile snapshots.
- A `public-snapshot` JSCalendar projection **MUST NOT** emit any `x-floatboat` path whose schema-alignment export policy is `trusted-feed-only`, `source-of-truth-only`, or `forbidden-runtime-state`.
- A `trusted-extended-feed` JSCalendar projection **MUST NOT** emit `source-of-truth-only` or `forbidden-runtime-state` paths; it **MAY** emit trusted-feed-only opaque IDs when needed for dedupe or re-binding.
- Profile-version 12 JSCalendar producers **MUST** apply the same safe-target rules as `.ics`: `x-floatboat.input.uri` and `x-floatboat.output.target`, when present, **MUST** contain an uppercase server-injected placeholder matching `{{[A-Z][A-Z0-9_]*}}`, **MUST NOT** contain token-like query parameters, and `x-floatboat.output.target` **MUST NOT** expose raw HTTP(S) hook/webhook URLs.

### 12.3 Floatboat Internal Schema Alignment

Version 0.12 extends the v0.11 conformance report so that JSCalendar projections are checked against the same export-profile and security-placeholder boundaries as `.ics`. The public field names align with the current Floatboat desktop/domain schema without making the internal database schema part of the wire protocol. The generated files `examples/schema-alignment.json` and `examples/conformance-report.json` are the machine-checkable companions to this section.

Normative alignment rules:

- A producer **MUST** choose an export profile: public snapshot or trusted extended feed (Section 5.2.1), and profile-version 12 producers **SHOULD** declare it with `X-FLOATBOAT-EXPORT-PROFILE` or `x-floatboat.exportProfile` in JSCalendar. The profile determines whether opaque identity fields may be emitted.
- A `public-snapshot` producer **MUST NOT** emit any field whose schema-alignment export policy is `trusted-feed-only` or `forbidden-runtime-state`. This includes `X-FLOATBOAT-EVENT-ID`, `X-FLOATBOAT-BINDING-ID`, `X-FLOATBOAT-TASK-ID`, `X-FLOATBOAT-WORKSPACE-ID`, `X-FLOATBOAT-WORKSPACE-NAME`, `X-FLOATBOAT-AUTOMATION-STATUS`, and `X-FLOATBOAT-EXECUTION-MODE`.
- A `trusted-extended-feed` producer **MUST NOT** emit fields whose schema-alignment export policy is `forbidden-runtime-state`; it **MAY** emit `trusted-feed-only` fields when needed for dedupe or re-binding.
- Conforming v0.12 producers **MUST NOT** emit runtime state such as `X-FLOATBOAT-LAST-RUN-STATUS`, run attempts, runtime session IDs, error stacks, or execution history.
- Source links such as internal `sourceEventId` and `originSourceEventId` are source-of-truth fields. A producer **MUST NOT** invent public `X-FLOATBOAT-SOURCE-EVENT-ID` properties for them.
- `X-FLOATBOAT-EXECUTION-MODE` maps to internal `AutomationTaskExecutionMode` and therefore uses lowercase `readonly` or `standard`. Trust levels, action capabilities, and detailed authorization remain source-of-truth-only.

The following summary table captures the key mapping:

| Internal field | Wire field | Export profile |
|---|---|---|
| `CalendarEvent.providerKind` | `X-FLOATBOAT-PROVIDER-KIND` / `x-floatboat.providerKind` | Public snapshot or trusted feed |
| `CalendarEvent.id` | `X-FLOATBOAT-EVENT-ID` / `x-floatboat.eventId` | Trusted feed only |
| `AutomationProfile.bindingId` | `X-FLOATBOAT-BINDING-ID` / `x-floatboat.bindingId` | Trusted feed only |
| `AutomationProfile.taskId` | `X-FLOATBOAT-TASK-ID` / `x-floatboat.taskId` | Trusted feed only |
| `AutomationProfile.workspaceId/name` | `X-FLOATBOAT-WORKSPACE-ID` / `X-FLOATBOAT-WORKSPACE-NAME` | Trusted feed only; explicit user opt-in for public export |
| `AutomationProfile.status` | `X-FLOATBOAT-AUTOMATION-STATUS` / `x-floatboat.automationStatus` | Trusted feed only |
| `AutomationProfile.executionMode` | `X-FLOATBOAT-EXECUTION-MODE` / `x-floatboat.executionMode` | Trusted feed only |
| `AutomationTriggerPolicy` | `VALARM.TRIGGER` or legacy `X-FLOATBOAT-AUTOMATION-TRIGGER-*` | Public snapshot or trusted feed |
| `TaskSpec.objective` | `X-FLOATBOAT-OBJECTIVE-REF` / legacy `X-FLOATBOAT-AUTOMATION-OBJECTIVE` | Public snapshot or trusted feed |
| `sourceEventId`, `originSourceEventId`, trust policy, action capabilities | no public wire field | Source of truth only |
| `lastRunStatus`, run attempts, runtime sessions, errors | no conforming v0.12 wire field | Forbidden runtime state |

Conformance-report requirements:

- `examples/conformance-report.json` **MUST** include at least one positive case for each generated valid `.ics` export profile used in the examples and at least one positive JSCalendar projection case.
- It **MUST** include negative `.ics` cases for: a public snapshot leaking a trusted-feed-only identity/control field; a trusted feed leaking forbidden runtime state; a profile-version 12 snapshot omitting `X-FLOATBOAT-EXPORT-PROFILE`; an `INPUT-URI` without a placeholder; an `INPUT-URI` containing a secret-like query parameter; and an `OUTPUT-TARGET` exposing a raw hook/webhook URL.
- It **MUST** include equivalent JSCalendar negative cases proving that `x-floatboat.exportProfile`, trusted-feed-only paths, runtime/source-of-truth paths, `x-floatboat.input.uri`, and `x-floatboat.output.target` are validated under the same boundary.
- A release of this specification **MUST NOT** be considered internally consistent unless every positive case is accepted and every negative case is rejected for the expected field(s).

---

## 13. Versioning and Migration

| Scenario | Requirement |
|---|---|
| Reword a prompt (semantics unchanged) | Same `ID`, increment `VERSION` |
| Rename a placeholder | Breaking change; **SHOULD** use a new `ID` |
| Deprecate an old template | Retain the body; events no longer reference it |
| v0.1 → v0.2 | A consumer **MUST** read legacy single triggers and `AUTOMATION-OBJECTIVE` compatibly; on export a producer **SHOULD** rewrite them as `VALARM` stages and `OBJECTIVE-REF`, and set `PROFILE-VERSION:2` |
| v0.2 → v0.3 | A consumer **MUST** ignore dependency fields if it does not implement task chaining; a producer that emits `STAGE-DEPENDS-ON` or `DEPENDENCY-POLICY` **MUST** set `PROFILE-VERSION:3` |
| v0.3 → v0.4 | A producer that emits non-time `TRIGGER-CONDITION` values **MUST** use the Level 1 grammar and set `PROFILE-VERSION:4`; a consumer that cannot parse the grammar **MUST NOT** fire the non-time trigger |
| v0.4 → v0.5 | A producer that emits `STAGE-ACTION` **MUST** use the core registry or an experimental `x-...` token and set `PROFILE-VERSION:5`; consumers **SHOULD** downgrade unrecognized valid actions to generic task handling |
| v0.5 → v0.6 | A producer that emits the JSCalendar projection **MUST** place Floatboat automation metadata under `x-floatboat` and set `x-floatboat.profileVersion:6` |
| v0.6 → v0.7 | A producer that emits Level 2 `TRIGGER-CONDITION` functions **MUST** set `PROFILE-VERSION:7`; consumers that support only Level 1 **MUST NOT** fire those triggers |
| v0.7 → v0.8 | A producer **MUST** emit lowercase `readonly` / `standard` execution modes, **MUST** choose an export profile, and **MUST NOT** emit runtime state; consumers **SHOULD** accept legacy `READONLY` / `ASSIST` / `AUTONOMOUS` aliases |
| v0.8 → v0.9 | A producer that declares `X-FLOATBOAT-EXPORT-PROFILE:public-snapshot` **MUST NOT** emit `trusted-feed-only` fields; generated examples include `public-snapshot.ics` and the verifier checks every generated `.ics` against its export profile |
| v0.9 → v0.10 | The generated conformance report **MUST** include positive export-profile cases and negative fixtures proving that public leaks, trusted-feed runtime state, and missing export profiles are rejected |
| v0.10 → v0.11 | `INPUT-URI` and `OUTPUT-TARGET` **MUST** use safe placeholders and **MUST NOT** expose secret-like query parameters or raw hook/webhook URLs; the conformance report includes negative fixtures for these cases |
| v0.11 → v0.12 | JSCalendar projections **MUST** obey the same export-profile and safe-target boundaries as `.ics`; generated conformance includes positive and negative JSCalendar fixtures |
| Client edit flow-back | Re-bind from the source of truth by `UID`; a missing automation layer **MUST** be reconstructed from the source of truth |

---

## 14. References

### 14.1 Normative References

- **[RFC2119]** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, 1997.
- **[RFC8174]** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, 2017.
- **[RFC5545]** Desruisseaux, B., Ed., "Internet Calendaring and Scheduling Core Object Specification (iCalendar)", RFC 5545, 2009.
- **[RFC9074]** Daboo, C., et al., "VALARM Extensions for iCalendar", RFC 9074, 2021.
- **[RFC5646]** Phillips, A., Davis, M., "Tags for Identifying Languages", BCP 47, RFC 5646, 2009.
- **[RFC3986]** Berners-Lee, T., et al., "Uniform Resource Identifier (URI): Generic Syntax", STD 66, RFC 3986, 2005.
- **[ISO8601]** ISO 8601, "Date and time — Representations for information interchange".

### 14.2 Informative References

- **[RFC7529]** Daboo, C., Lemonnier, G., "Non-Gregorian Recurrence Rules in iCalendar", RFC 7529, 2015.
- **[RFC8984]** Jenkins, N., Stepanek, R., "JSCalendar: A JSON Representation of Calendar Data", RFC 8984, 2021.
- **[RFC5546]** Daboo, C., Ed., "iCalendar Transport-Independent Interoperability Protocol (iTIP)", RFC 5546, 2009.
- **[AOE-RESEARCH]** Automation-task research (13 scenario and framework documents), 2026.

---

## Appendix A. Field Index

All prefixed with `X-FLOATBOAT-`.

- **Calendar-level**: `EXPORT-SCHEMA`, `PROFILE-VERSION`, `EXPORT-PROFILE`, `PROMPT-TEMPLATE`
- **Event-level — identity/context**: `PROVIDER-KIND`, `EVENT-ID`, `BINDING-ID`, `TASK-ID`, `WORKSPACE-ID`, `WORKSPACE-NAME`
- **Event-level — control**: `EXECUTION-MODE`, `AUTOMATION-STATUS`, `URGENCY`
- **Event-level — objective**: `OBJECTIVE-REF`, `AUTOMATION-OBJECTIVE` (legacy)
- **Event-level — trigger**: `TRIGGER-TYPE`, `TRIGGER-CONDITION`, `AUTOMATION-TRIGGER-ANCHOR` (legacy), `AUTOMATION-TRIGGER-OFFSET-SECONDS` (legacy), `AUTOMATION-TRIGGER-AT` (legacy)
- **Event-level — I/O & observability**: `INPUT-SOURCE`, `INPUT-URI`, `OUTPUT-CHANNEL`, `OUTPUT-TARGET`, `ALERT-CHANNEL`, `RETRY-POLICY`, `TIMEOUT`, `DRY-RUN`, `ROLLBACK-HINT`
- **Event-level — recurrence**: `RECUR-TYPE`, `LUNAR-RULE`, `JIEQI`, `RESCHEDULE-RULE`
- **Stage-level (inside VALARM)**: `STAGE-ID`, `STAGE-ACTION`, `STAGE-DEPENDS-ON`, `DEPENDENCY-POLICY`, `OBJECTIVE-REF`/`OBJECTIVE`, `OUTPUT-CHANNEL`/`OUTPUT-TARGET` (override), `EXECUTION-MODE` (override)

## Appendix B. Examples

| File | Description |
|---|---|
| `examples/before.ics` | Original expanded form (2 events, single trigger, inline objective) |
| `examples/after.ics` | Template-DRY rewrite whose expanded objectives match `before.ics` byte-for-byte |
| `examples/public-snapshot.ics` | v0.12 public-snapshot example that omits trusted-feed-only identity/control fields and runtime state |
| `examples/multi-stage.ics` | Multi-stage `VALARM` + stage dependencies + output channels + execution modes + recurrence (product launch, T−14 → T+1). This example represents an already-approved task, so it uses `standard` mode with `DRY-RUN:FALSE`; per Section 5.2.5 a newly authorized `standard` automation **SHOULD** instead start with `DRY-RUN:TRUE`. |
| `examples/threshold-trigger.ics` | Non-time `THRESHOLD` trigger with a Level 1 `TRIGGER-CONDITION` expression |
| `examples/trend-trigger.ics` | Non-time `THRESHOLD` trigger using v0.7 Level 2 condition functions |
| `examples/jscalendar-multi-stage.json` | Official JSCalendar projection of the multi-stage launch example |
| `examples/schema-alignment.json` | v0.12 internal-schema alignment and export-profile policy matrix |
| `examples/conformance-report.json` | v0.12 positive/negative conformance report for iCalendar and JSCalendar export-profile/security-placeholder validation |
| `tools/build_examples.py` | Generates the above examples and runs folding, dependency, stage-action, JSCalendar, JSCalendar export/security, schema-alignment, export-profile, security-placeholder, negative-fixture, condition, and equivalence checks |

## Appendix C. Change Log

- **0.12 (revision, 2026-06-09)**: editorial and conformance refinements that do not change the profile-version 12 field set. Corrected the `PROFILE-VERSION` value statement to `12`; reworded the execution-mode and stage-action requirements to a version-relative, emit-conditional form. Added `COUNT` to the Level 2 comparison-only rule and reserved the eight Level 2 function names; added lexical/whitespace rules to the condition grammar and noted that a general `NOT` operator is unsupported. Made `(ID, VERSION)` the unique template key with `LANG` as annotation-only. Redefined `OUTPUT-TARGET` as an **OPTIONAL** hint for the primary `OUTPUT-CHANNEL` token (per-channel targets resolved in the source of truth), clarified the stage-override interaction, and added a generated-example check that `OUTPUT-TARGET` only appears with a non-empty `OUTPUT-CHANNEL`. Added a Section 4.1 producer requirement that an exported executable task carry both an explicit trigger and an output channel. Added informative notes on the non-IANA template parameter names and on the `DRY-RUN:FALSE` multi-stage example.
- **0.12** (2026-06-08): extended export-profile and safe-target conformance to JSCalendar projections, including positive and negative JSON fixtures.
- **0.11** (2026-06-08): added machine-checkable security-placeholder validation for `INPUT-URI` and `OUTPUT-TARGET`, including negative fixtures for missing placeholders, secret-like query parameters, and raw hook/webhook URLs.
- **0.10** (2026-06-08): added a generated conformance report with positive export-profile cases and built-in negative fixtures that must be rejected.
- **0.9** (2026-06-08): added a generated `public-snapshot.ics` example and export-profile conformance validation; `public-snapshot` now machine-checkably excludes trusted-feed-only fields and forbidden runtime state.
- **0.8** (2026-06-08): aligned field names with Floatboat's internal calendar/automation schema, defined public-snapshot vs trusted-feed export profiles, changed canonical execution-mode tokens to `readonly` / `standard` with legacy aliases, and added generated schema-alignment validation.
- **0.7** (2026-06-08): added Level 2 `TRIGGER-CONDITION` functions for time windows, aggregation, rate-of-change, and regular-expression matching; added `trend-trigger.ics`.
- **0.6** (2026-06-08): defined the official JSCalendar projection under `x-floatboat`, added `jscalendar-multi-stage.json`, and added projection consistency validation against the `.ics` stage structure.
- **0.5** (2026-06-08): promoted `STAGE-ACTION` from an open recommended set to a stable core registry with `x-...` experimental extension tokens, and added generated-example validation for stage actions.
- **0.4** (2026-06-08): standardized the Level 1 `TRIGGER-CONDITION` expression grammar for non-time triggers, added a threshold-trigger example, and added generated-example validation for condition syntax.
- **0.3** (2026-06-08): added stage dependency graphs (`STAGE-DEPENDS-ON`, `DEPENDENCY-POLICY`), structured token-list encoding rules, and dependency validation in the generated multi-stage example.
- **0.2** (2026-05-29): added multi-stage `VALARM` triggering, `TRIGGER-TYPE`, recurrence (`RECUR-TYPE`/lunar/solar-term/working-day adjustment), the input/output and observability property families, `URGENCY`, standardized execution modes, the Security Considerations section, and the relationship to JSCalendar; fixed the emoji/punctuation/folding equivalence of the examples; upgraded the document form to a specification standard.
- **0.1**: first version, defining `PROMPT-TEMPLATE` and `OBJECTIVE-REF`, single trigger, and the compatibility matrix.

## Appendix D. Future Work

- Reverse compressor: expanded `.ics` form → template extraction → generated multi-stage form.
- Real-client compatibility testing; fill in the survival matrix with observed behavior and dates.
