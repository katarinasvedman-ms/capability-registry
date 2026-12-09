# Agent Boundary Toolbox conventions

## Explicit pins

Bindings use the JSON key `id|scope|version` for the composite catalog key.
Legacy ID-only binding maps remain accepted only for an unambiguous catalog
entry; new generated maps use the full key.

The base logical MCP name is the ID with dots replaced by underscores.
Toolbox server labels (for example `server___`) and gateway prefixes are
transport bindings, never part of capability identity. Pinned `tool_name`
stores the exact wire name, including any prefixes or retained legacy alias.
It may differ from the newly derived logical name for an immutable existing
deployment. Offline migration does not republish a Toolbox or change its pins.
New local mocks advertise derived names. Skill bindings carry `skill_name`
separately so resource names and factory manifests stay byte-for-byte unchanged.

Bindings contain a Foundry project endpoint, Toolbox name, numeric version
and trust tier. Skill bindings also contain a member version; tool bindings
contain the exact service-advertised tool name. Changing a promoted default
must not silently update a pinned consumer.

The shared transport validates discovery and input schemas, bounds response
sizes and rejects repeated pagination cursors. It retries safe metadata reads
for transient failures, but never automatically retries tool execution.
Keep authentication credentials outside catalog and binding files.

## Skills

Skills are MCP resources, not tool definitions. Discovery reads
`skill://index.json`; final loading uses `resources/read`.
The index is not an approval, role or organizational-scope authority.
Multi-file skills are archives that the SDK adapter materializes only when
selected. Temporary directories are removed when the provider closes.

## Search and policy

Search relevance is not authorization. Apply lifecycle, scope, trust-tier,
permissions and review filters before ranking. A metadata index cannot replace
the independent exact-call checks performed by the execution boundary.

The core MCP transport explicitly negotiates the legacy protocol supported by
its parser. Do not advertise a newer protocol merely by changing a header;
use a conforming client/server pair for your deployed protocol version.

## Trust tiers and gateway integration

Use separate projects and explicit deployment grants for different trust
tiers. The placeholder `project-tiers.json` is validation configuration,
not an Azure role assignment or network boundary.

For the gateway/verifier path, distinguish upstream identity from the
original caller whose lease is being verified. Carry reserved lease data
separately from business inputs and remove it before input validation.
See [architecture](governance-design.md) for the execution-assertion flow.
