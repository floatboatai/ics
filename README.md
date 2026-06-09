# Floatboat iCalendar Automation Extension

> Languages / 语言: **English** · [简体中文](./README.zh-CN.md)

**`FB-ICAL-AUTO`**

> A set of `X-FLOATBOAT-*` extension properties layered on top of standard iCalendar (RFC 5545) that turn **a calendar event into a sequence of AI-Agent tasks executed automatically at the right moments** — without breaking display in any ordinary calendar client.

`Version 0.12` · `Status: Draft Standard` · `Profile: calendar-event-extension` · `Base: RFC 5545 / RFC 9074`

---

## What it is

iCalendar describes *when something happens*, not *what should be done automatically when it does*. This extension adds the latter: it makes a calendar event a portable carrier for an automation task, expressing the recurring skeleton found across real-world automation:

```
a date / event  →  count back into T−N / T+N stages  →  per-stage deliverables  →  push channels
```

Ordinary clients that ignore all extension properties still display the event correctly; only the Floatboat engine reads and executes them.

## Repository layout

| Path | Contents |
|---|---|
| **[`SPEC.md`](./SPEC.md)** | **The specification** (normative, authoritative): terminology, property definitions, triggering / recurrence / expansion / execution / security |
| [`SPEC.zh-CN.md`](./SPEC.zh-CN.md) | Chinese translation of the specification |
| `examples/before.ics` | Original expanded form (single trigger, inline objective) |
| `examples/after.ics` | Template-DRY rewrite whose expanded objectives match `before.ics` byte-for-byte |
| `examples/public-snapshot.ics` | Public snapshot example that omits internal IDs, trusted-feed controls, and runtime state |
| `examples/multi-stage.ics` | Multi-stage `VALARM` example with dependencies: a product launch, T−14 → T+1 |
| `examples/threshold-trigger.ics` | Non-time `THRESHOLD` trigger example using the Level 1 condition grammar |
| `examples/trend-trigger.ics` | Non-time `THRESHOLD` trigger example using v0.7 Level 2 condition functions |
| `examples/jscalendar-multi-stage.json` | Official JSCalendar projection of the multi-stage example |
| `examples/schema-alignment.json` | v0.12 internal-schema alignment and export-profile policy matrix |
| `examples/conformance-report.json` | v0.12 iCalendar/JSCalendar export-profile and security-placeholder conformance report |
| `tools/build_examples.py` | Generates the examples and runs folding, dependency, stage-action, JSCalendar, JSCalendar export/security, schema-alignment, export-profile, security-placeholder, negative-fixture, condition, and equivalence checks |
| `CLAUDE.md` | Repo development / pitfall conventions |

> Normative content lives in `SPEC.md`; this README is only a guide.

## Quick start

```bash
# Regenerate examples and verify after.ics objectives expand byte-for-byte
uv run --no-project tools/build_examples.py
```

Expected output: line-folding, dependency-graph, stage-action, JSCalendar projection, JSCalendar export/security, schema-alignment, export-profile, security-placeholder, negative-fixture, trigger-condition, and equivalence checks print `[PASS]`, and the run ends with an "all checks passed" summary.

## Design highlights

- **Three-layer separation** — Presentation (standard iCal) / Automation (`X-FLOATBOAT-*`) / Source of Truth (server). The `.ics` is an export snapshot, not a database.
- **Multi-stage triggering, dual-track binding** — each T−N/T+N stage is a native `VALARM` (a client-visible reminder); stage metadata rides in `X-*` inside the `VALARM` (authoritative for the engine). The engine never depends on extension survival in clients.
- **Task-chain dependencies** — stages can declare prerequisite stages with `STAGE-DEPENDS-ON` and a dependency policy, while all runtime state remains in the server-side source of truth.
- **Non-time trigger grammar** — `TRIGGER-CONDITION` has a small Level 1 expression grammar for threshold, webhook, and event triggers.
- **Level 2 condition functions** — optional functions cover trailing windows, aggregation, rate-of-change, and bounded regex matching.
- **Registered stage actions** — `STAGE-ACTION` has a stable core vocabulary plus `x-...` experimental extension tokens.
- **Official JSCalendar projection** — JSON exports place automation metadata under `x-floatboat` and are validated against the `.ics` stage structure plus the same export/security boundaries.
- **Schema-aligned export profiles** — public snapshots omit internal IDs, trusted-feed controls, and runtime state; trusted Floatboat feeds may carry opaque IDs for re-binding and dedupe. Generated examples and built-in negative fixtures are checked against this policy.
- **Machine-checkable safe targets** — `.ics` and JSCalendar URI/target fields must use server-injected placeholders and cannot leak token-like query parameters or raw hook/webhook URLs.
- **Recurrence incl. non-Gregorian** — Gregorian uses `RRULE`; lunar and solar-term dates cannot be expressed natively, so the engine pre-computes them into `RDATE` while `X-*` preserves the semantics.
- **The three essentials of automation** — input (`INPUT-*`) / trigger / output (`OUTPUT-CHANNEL`), plus a separate failure `ALERT-CHANNEL` and observability (`RETRY` / `DRY-RUN` / `TIMEOUT`).
- **Execution modes aligned with Floatboat internals** — `readonly` / `standard`; fine-grained autonomy stays in server-side trust policies and action capabilities.
- **Security boundary (hard constraint)** — secrets, signed webhook URLs, PII and runtime state **never go into `.ics`**; use `{{placeholders}}` with real values on the server; events are re-bound by `UID` after client edits.
- **Standards-legal + backward-compatible** — only RFC 5545-sanctioned `x-prop`; the v0.1 single trigger and `AUTOMATION-OBJECTIVE` are retained.

## Compatibility & security (read SPEC §11–§12 first)

Extension properties survive a read-only import reasonably well, but reliability drops sharply after editing in Google/Outlook or round-tripping through CalDAV. Therefore the **source of truth must live on the server** and the `.ics` is only a snapshot. No secret may ever be written into a `.ics`.

## Roadmap (see SPEC Appendix D)

- [ ] Reverse compressor: expanded form → auto-extract templates, emit multi-stage `after`
- [ ] Real-client compatibility testing; fill in the survival matrix

## Status

This is an **independent draft**, not yet submitted for official Floatboat review; v0.12 aligns the field names and export boundaries with the current Floatboat internal calendar/automation schema and includes positive/negative conformance evidence for iCalendar and JSCalendar export-profile/safe-target checks. Implementations and feedback are welcome.
