# Collaboration Guidelines

## Purpose

This document defines team-wide working rules so the prototype can be built in parallel without losing consistency.

## Shared Principles

- optimize for a working, explainable prototype
- keep module boundaries clear
- document decisions early
- prefer reproducible local setup over ad-hoc fixes
- do not hide assumptions inside private notes or local-only scripts

## What Everyone Must Contribute

Every team member is responsible for:

- understanding the overall architecture
- documenting assumptions and open questions in their area
- keeping their module consistent with agreed interfaces
- making their work understandable to someone else in the team
- contributing to the final reproducibility of the prototype

## Definition of Done for a Module

A module is only considered done if:

- the implementation works for the agreed baseline use case
- setup or usage steps are documented
- interfaces to other modules are clear
- important tradeoffs are written down
- another team member can understand how to run or test it

## Documentation Expectations

Each module owner should maintain:

- a short module description
- setup or runtime requirements
- known limitations
- open improvement ideas

Cross-project documentation should stay in `docs/`.

## Decision-Making Rule

If a technical choice affects more than one module, it should be recorded in [decision-log.md](decision-log.md) before implementation diverges.

Examples:

- vector database choice
- embedding model choice
- local LLM runtime choice
- chunking strategy
- metadata schema

## Interface Rule

Module owners may optimize internally, but they should not break agreed interfaces without informing the rest of the team first.

## Recommended Review Focus

When reviewing work, prioritize:

- interface clarity
- reproducibility
- source traceability
- retrieval quality impact
- simplicity of operation on a new device

## Documentation Artifacts Required for the Final Prototype

- updated root README
- architecture overview
- module architecture
- setup and startup instructions
- evaluation notes
- known limitations and future improvements

## Open Questions Handling

If a team member is unsure about a technical path, they should:

1. describe the problem briefly
2. list one or two realistic options
3. recommend one option and why
4. escalate only the decision, not the whole module

This keeps coordination effort low while still allowing informed technical choices.
