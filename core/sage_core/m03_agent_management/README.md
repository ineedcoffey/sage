# M3 Agent Management

The only part of SAGE Core that agents talk to: enrollment, heartbeats and status, task queue, results and evidence. The skeleton has only `POST /agent/v1/heartbeat` (router.py).

- **SDD:** Section 4.3 (low-level design: 5.3)
- **Owner (project plan):** Ahmet Buğra Kara
- **Main interfaces:** /agent/v1, /api/v1/agents
