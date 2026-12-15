# Contributor instructions

This repository is a Python solution accelerator for a governed capability
registry. Read README.md and docs/contract.md before changing the contract,
selection policy or adapters.

- Use Python 3.13. Keep the Copilot SDK and MAF dependency sets in separate
  environments; use their existing lock files.
- Keep catalog examples synthetic and deployment bindings as placeholders.
  Never commit credentials, customer data or private operational artifacts.
- Selection reads metadata, never capability bodies, and must not widen
  trusted caller permissions, scope or risk tiers.
- Preserve immutable version checks, input-schema validation, exact-call lease
  verification, replay rejection and audit redaction.
- Run the offline checks documented in docs/setup.md. Cloud mutation or
  deployment requires explicit authorization.

## Independent verification boundary

Do not read, clone, modify or push to
`katarinasvedman-ms/agent-boundary-conformance`. Security tests there are owned
by a separate verification process. Do not alter those tests to make
implementation checks pass.

scripts/verify-agent-isolation.sh is owner-run only. Do not execute it, and do not change its probe targets.
