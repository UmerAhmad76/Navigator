# Source review

Review scope covers the supplied Python modules, React client, static site, tests and build configuration, plus the changes in this package. No upstream architecture specification or Git history was available in the workspace. This is an implementation review by the author. A separate reviewer, penetration test and external infrastructure review remain outstanding.

| Original observation | Change | Remaining exposure |
|---|---|---|
| An in-memory key session disappeared on restart | Database sessions, Argon2id, scoped accounts, MFA, expiring JWT and rotating random refresh secrets | No account recovery workflow or token family alarm on reuse |
| All reads used global history | Tenant filters on runs, frames, events, CSV, workflows, policy and administration | Shared database owner, no PostgreSQL row-level security. All tenant viewers can read evidence |
| Requests could be submitted repeatedly | Optional UUID with unique tenant constraint, row locking on decisions, lease generation check on completion | A new UUID represents a fresh submission. Actions on a website can outlive cancellation |
| Stale work only changed status | Read-only checkpoints and bounded retries, interrupted writes | State of an external site can change between reads. Manual reconciliation for uncertain writes |
| Only one page and three English commands | Separate bounded action interpreter and explicit origin registry | No arbitrary browsing, private login connectors or persistent cross-run browser sessions |
| Browser shared worker environment | Dedicated Playwright service with isolated target network, dropped capabilities, tmpfs and no database secrets | Chromium process sandbox is not enforced by this configuration. The Playwright control port must remain private. Restriction to trusted local sites is essential |
| Unrestricted job errors could expose page text | Worker returns exception type with evidence reference | Credentials typed into a plan or rendered on a page may persist unencrypted. Password-field masking alone cannot redact arbitrary content |
| Existing policy could be applied only at creation | Policy checked on submit and again at execution | Rules can change between check and action. Approval can be by the submitting operator |
| Screenshots and actions lacked integrity controls | Chained HMAC for login, access changes, template and approval decisions | Run evidence itself is unsigned. Chain suffix deletion is undetectable without external anchors |
| Mutable database schema creation | Transactional Alembic baseline, backup and restore tooling | No automatic data retention or point-in-time recovery |
| Benchmark artifact could be mistaken for current results | Fixed fixture regression suite, tenant-specific measured reports | Limited diversity. No real customer site data or generalization guarantee |

## Release blockers

1. Enforce a verified browser process sandbox and protected network egress before untrusted content. Unprivileged containers and request interception do not fully isolate hostile sites.
2. Replace database-owner access with least privilege and add row-level policies, account lifecycle controls, durable key management, recovery codes and off-host audit anchoring.
3. Add credential references for sites, evidence redaction, encrypted storage, upload and response streaming limits, retention and user-visible deletion policies. Never use production credentials in workflow values.
4. Split Beat from worker for multiple replicas. Add dead-letter handling, stronger cancellation semantics, sustained load testing, failure injection and a recovery rehearsal against a production-sized clone.
5. Collect authorized diverse training data, independently labeled element matches, untouched site splits and larger calibration sets. Review model thresholds and distribution drift before expanding automation permissions.
6. Complete accessibility and security review, dependency locking and signed delivery. The CI image artifact is an input for a deployment process. No external site is deployed by this package.
