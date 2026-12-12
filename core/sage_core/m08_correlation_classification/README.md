# M8 Correlation and Classification

Matches alerts to test executions and assigns the outcome (Invalid, Prevented, Detected, Logged Only, Not Logged) with the five SRS rules. No AI involved.

- **SDD:** Section 4.8 (low-level design: 5.8)
- **Owner (project plan):** Ahmet Buğra Kara; Ali Baran Gündoğan (reference test data; critical module: changes need his approval)
- **Main interfaces:** CorrelationService, OutcomeClassifier
