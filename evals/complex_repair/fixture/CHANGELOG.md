# Releases

## 1842

- Upgrade the vendored synthetic Quote SDK from 1.8 to 2.0.0.
- Switch the pricing integration to the v2 quote API.
- Retain the public order REST contract and SQLite schema.
- Increase SQLite's busy timeout to five seconds after a noisy readiness run.

Deployment liveness passed; the post-deployment order canary failed.
