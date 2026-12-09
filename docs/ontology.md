# PolicyFlow ontology v0.1

PolicyFlow represents policy as a temporal process rather than a collection of documents.

## Core objects

### Observation

A record that PolicyFlow retrieved a source at a particular time.

An observation answers: **what did the source look like when we saw it?**

Minimum properties:

- `observation_id`
- `source_id`
- `observed_at`
- `canonical_url`
- `content_hash`
- `raw_ref` or preserved raw payload

Observations are append-only.

### Document

A source artefact with continuing identity across versions, for example a consultation paper, Bill, statutory instrument, policy statement or Handbook provision.

A document answers: **what artefact is this?**

A document may have many observations/versions.

### Event

A material occurrence at a point in time or over a defined interval.

An event answers: **what happened?**

Examples:

- consultation published;
- consultation closed;
- government response published;
- Bill introduced;
- amendment agreed;
- SI laid;
- SI made;
- rule amended;
- commencement date reached;
- policy delayed;
- proposal withdrawn.

Events should reference their evidence.

### Flow

A coherent policy/regulatory process composed of related events.

A flow answers: **what process are these events part of?**

Flows can branch, merge, pause, restart or terminate. They are not assumed to be linear.

Example:

```text
announcement
   ↓
consultation
   ↓
response
   ├── draft SI
   │      ↓
   │    final SI
   │
   └── FCA consultation
          ↓
       policy statement
          ↓
       handbook rule
```

### Entity reference

PolicyFlow does not store entities. An `entity_ref` is an identifier plus the scheme that issued it:

```json
{"id": "fca", "scheme": "policygraph"}
```

Names, aliases, types and profiles live in PolicyGraph and in the shared contracts in `mindblastsg/policy-data-core`. Events may cite `actor` and `affected_entities`. Flows may cite `lead_institutions`. Those fields point at an entity. They do not describe it.

`scheme` is an external namespace such as `policygraph`, `lei`, `fca-frn` or `companies-house`. PolicyFlow does not enumerate schemes and does not check the identifier's checksum.

### Dependencies

Procedural dependencies stay in PolicyFlow. A flow lists the events that belong to it. An event records `previous_state` and `new_state`.

Typed edges between entities, including lobbying, enforcement and influence, are not a PolicyFlow schema. They belong to PolicyGraph and to `policy-data-core`.

## Policy state model

The initial state vocabulary is intentionally broad:

```text
IDEA
ANNOUNCED
UNDER_REVIEW
CONSULTATION
PROPOSED
LEGISLATING
MADE
IMPLEMENTING
IN_FORCE
AMENDED
DELAYED
WITHDRAWN
REPEALED
SUPERSEDED
```

Flows are not required to visit every state.

## Time model

PolicyFlow must distinguish:

- `observed_at`: when PolicyFlow saw the information;
- `published_at`: when the source says the information was published;
- `event_at`: when the represented event occurred;
- `effective_at`: when a legal/regulatory change takes effect;
- `valid_from` / `valid_to`: interval during which a flow state is valid.

This distinction is required for historical reconstruction and eventual event studies.

## Evidence and derivation

A claim may be:

- `SOURCE`: explicitly present in authoritative/formal source material;
- `DERIVED`: deterministically computed from source material;
- `MACHINE_EXTRACTED`: probabilistic extraction/classification;
- `RESEARCHER`: human research judgement;
- `HYPOTHESIS`: deliberately unconfirmed research proposition.

PolicyFlow must never silently promote a machine-extracted or hypothesis field into `SOURCE`.

## Out of scope

Entity identity, lobbying, enforcement, influence and economic exposure belong to PolicyGraph and to `mindblastsg/policy-data-core`. PolicyFlow records the policy flow and cites those projects by `entity_ref`.
