# M11 Audit, Backup, and Retention

Append-only, hash-chained audit log (audit.record()), backups with pg_dump/pg_restore, and the daily retention job.

- **SDD:** Section 4.11 (low-level design: 5.11)
- **Owner (project plan):** Ahmet Buğra Kara
- **Main interfaces:** audit.record(); /api/v1/audit-log, /api/v1/backups
