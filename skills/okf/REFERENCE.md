# OKF v0.2 — condensed field reference

Normative source: <https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md>.
This file is a lookup table, not a replacement. Fetch the spec when a question is not
answered here.

## Conformance (§11)

A bundle is conformant if:

1. every non-reserved `.md` file contains a parseable YAML frontmatter block;
2. every frontmatter block contains a non-empty `type`;
3. every reserved filename (`index.md`, `log.md`) follows §8/§9 when present.

Consumers MUST treat a bare `verified` mapping as a one-element list, MUST NOT reject a
concept for missing optional families, and MUST NOT reject a bundle for: missing optional
fields, unknown `type` values, unknown extra keys, broken cross-links, or missing
`index.md`. Everything beyond the three rules above is soft guidance — which is why the
house rules in SKILL.md are stricter than the spec.

## Frontmatter families

| Field | Status | Shape |
|---|---|---|
| `type` | **required** | short string, e.g. `BigQuery Table`, `Metric`, `Playbook` |
| `title` | recommended | string |
| `description` | recommended | single sentence |
| `resource` | recommended | URI / bundle-relative path identifying the underlying asset |
| `tags` | recommended | list of strings |
| `sources` | optional | list of `{id, resource, title, author, usage_count, last_modified}` |
| `usage_window` | optional | `{from: <ISO>, to: <ISO>}` |
| `generated` | optional | `{by: <actor>, at: <ISO>}` |
| `verified` | optional | mapping **or** list of `{by: <actor>, at: <ISO>}` |
| `status` | optional | `draft` \| `stable` \| `deprecated` (default `stable`) |
| `stale_after` | optional | ISO instant; content is stale on/after it |
| `okf_version` | bundle-root `index.md` only | `"0.2"` |

All datetime values use ISO 8601 with an explicit UTC offset: `2026-06-30T14:00:00Z`.

### Actors

- `<producer>/<version>` — agent, e.g. `reference_agent/gemini-2.5-pro`
- `human:<id>` — person, e.g. `human:ahormati`
- `process:<id>` — automation, e.g. `process:finance-nightly`

### Trust tiers (derived from `verified`, never written)

| `verified` content | Tier |
|---|---|
| absent | unverified |
| only non-`human:` actors | machine-confirmed |
| any `human:<id>` actor | human-reviewed |

### Per-claim attribution

Markdown footnotes whose keys match `sources[].id`:

```markdown
Revenue excludes cancelled orders.[^rfc-orders]

[^rfc-orders]: Orders RFC, §4.
```

## Path-valued fields

Accept absolute URLs, bundle-relative paths starting with `/`, or relative paths.
`references/` is the conventional subdirectory for mirrored external material, run
instructions, or code.

## Attested Computation

```yaml
type: Attested Computation
runtime: bigquery        # REQUIRED: bigquery | postgres | dbt | python | Looker
parameters:
  - { name: start_date, type: DATE, required: true }
computation: /references/sql/revenue.sql   # optional; otherwise a body fence
executor:
  resource: /references/executors/bq.md
  receipt: [job_id, bytes_billed, completed_at]
attester:
  resource: /references/attesters/revenue.py
```

The computation is supplied **either** inline as a single fenced block under a
`# Computation` heading **or** by path in `computation` (then omit the body fence).
Agents supply parameter *values* only — an agent must never edit the computation itself.

`verified` confirms the *definition* matches policy (slow, stored in the bundle).
Attestation confirms a *single run* used the sanctioned method (produced at runtime, not
stored). Failing attestations must be surfaced, never silently dropped.

## Example concept document (from the spec)

```markdown
---
type: BigQuery Table
title: Customer Orders
description: One row per completed customer order across all channels.
resource: https://console.cloud.google.com/bigquery?p=acme&d=sales&t=orders
tags: [sales, orders, revenue]
generated: { by: reference_agent/gemini-2.5-pro, at: 2026-05-28T14:30:00Z }
---

# Schema

| Column        | Type      | Description                              |
|---------------|-----------|------------------------------------------|
| `order_id`    | STRING    | Globally unique order identifier.        |
| `customer_id` | STRING    | Foreign key into [customers](/tables/customers.md). |

# Joins

Joined with [customers](/tables/customers.md) on `customer_id`.
```

## Versioning

`<major>.<minor>`. Minor bump = backward-compatible additions; major bump = breaking
changes. v0.2 broke from v0.1 by replacing `timestamp` with `generated: {by, at}` and the
`# Citations` body list with the `sources` frontmatter family.
