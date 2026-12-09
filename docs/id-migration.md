# Agent Boundary ID migration

**Not applied.** The phase-one preflight encountered the explicit stop
condition before any catalog, binding, schema or runtime changes.

Fifteen of the retained 28 entries require a `domain` change to satisfy both
lowercase capability paths and exact CR001 domain equality. Two workflow
handoffs also conflict with the proposed A2A-only handoff contract.

See [the phase-one report](changes/01-rekey.md) for the complete affected-entry
list, input hashes, scope findings, judgement calls and checks not performed.
Existing IDs and frozen evidence remain unchanged. No completed mapping or
parity result should be inferred from this status document.
