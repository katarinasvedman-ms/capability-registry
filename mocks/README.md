# Synthetic capability examples

These deterministic examples never contact business systems. Build status,
ticket creation, release deployment and hardware ordering return synthetic
results only.

`mocks.server` is a local metadata/tool fixture for adapter development.
`mocks.secured` demonstrates independent policy, identity, exact-call lease
and replay checks. Its A2A endpoint accepts a synthetic handoff.

Do not expose the unprotected fixture as a business execution route. Supply
your own deployment configuration and real approval authority before adapting
the secured example to real side effects.
