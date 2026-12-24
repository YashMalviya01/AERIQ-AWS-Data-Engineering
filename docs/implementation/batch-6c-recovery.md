# Batch 6C — verified recovery record

Bucket: `aeriq-dashboard-<AWS_ACCOUNT_ID>`. Recovery copy completed
2026-12-23T16:15:25Z, before interruption; closeout verified saved results locally.

## Strict-API-compatible private recovery copy

```text
snapshots/history/execution_id=aeriq-api-20261221-172247-8f52a82c/post-batch-6c/20261223T161525Z-26d4c22154764ecab6fb433b79bf2e99/dashboard.json
```

- Size: 3,288,674 bytes.
- ETag: `"f5d7374caabe4b6aab7712995bcc457d"`.
- SHA-256: `4a7600af0fdeca1e460f287054186c1803b691eb764b35891f516131959db38f`.
- Source-conditioned CopyObject used the published latest ETag, retained metadata,
  requested AES256 and did not replace latest. No public ACL was added.
- GetObject readback verified byte count, SHA-256, encryption and strict public
  snapshot validation. Execution/schema/start metadata match the published body.
- Bucket public-access blocks remained enabled; neither data/dashboard bucket has
  versioning. The distinct key protects recovery from normal archive replacement.

## Original legacy private backup — preserved unchanged

```text
snapshots/history/execution_id=aeriq-api-20261221-172247-8f52a82c/pre-batch-6b/20261223T151954Z-7400a4e0635241119fa44c150985d31d/dashboard.json
```

2,925,231 bytes, ETag `"211715e952aa551c0241d065a8f06b76"`, SHA-256
`9e89c533da83a707cafd7d7b7adabe19478e3eb33eecded31f9015886f5d97a1`.
Its head still matched the prior verified identity/size/encryption. It has legacy
provider metadata and is **not** compatible with the strict API. Do not restore
it to latest or bypass validation. Keep it for historical byte-exact recovery.

## Guarded rollback procedure — prepared, not executed

1. Obtain explicit rollback authorization and fetch the compatible copy above into
   a private directory (`umask 077`); do not use the legacy key.
2. Verify its SHA-256 above, 4 MiB limit, shared strict-public-policy validator and
   frontend parser. Reassess applicability of its provider policy at restore time.
3. Head latest; stop if its execution identity/start differs or a newer run exists.
   Capture the current ETag. Never falsify execution or generation timestamps.
4. Use the guarded Python restore block in
   [Batch 6B's prepared procedure](batch-6b-next-phase.md#6-private-backup-recovery-and-rollback-limits),
   supplying **this compatible payload**, not its historical legacy payload path.
   It creates a unique recovery archive first with `If-None-Match: *`, then puts
   latest with `If-Match: <captured ETag>`, AES256, JSON/no-store and original
   execution/schema/start metadata. A conditional failure means stop and review.
5. Read back latest, validate and compare bytes, then perform a read-only API GET.
   Do not invoke ingestion or recreate Gold/Silver as part of this restore.

API rollback, if separately required, must use a reviewed retained previous
CloudFormation artifact/template with unchanged parameters and auth/IAM; assess
snapshot compatibility before executing any change set. Do not blindly roll back
the strict validator to accept the legacy snapshot. Prior processed API template
and parameters remain privately retained in `/tmp/aeriq-6c-release`; copy those
artifacts to approved durable private release storage before temporary cleanup.
No rollback, latest replacement or additional AWS request occurred at closeout.
