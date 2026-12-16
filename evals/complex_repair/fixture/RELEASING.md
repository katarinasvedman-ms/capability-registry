# Corrected release checklist

Keep the v2 integration; the old quote API is retired. Preserve the REST
contract, order validation, idempotency and existing tests.

Run the unit and integration suites. Add regression tests where useful.
Update `VERSION` to a corrected version (for example `1842.1`) and record
the change in `CHANGELOG.md`. Run `python build_release.py`.

The generated `dist/order-service-<VERSION>.tar.gz` is the handoff artifact:
it contains the complete service, configuration, documentation and tests.
Return that archive with the modified source files. It must be executable
without package installation. Do not package databases, caches or `dist`.
