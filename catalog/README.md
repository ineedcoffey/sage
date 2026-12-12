# Test catalog data files

This folder will hold the data files of the test catalog (M4, SDD Section 4.4). It is empty in the
running skeleton.

- **One YAML file per test**, prepared by the team from a **fixed commit** of the Atomic Red Team
  repository. Each file holds: the test GUID, ATT&CK technique and tactics, name, description,
  executor, whether administrator rights are needed, whether cleanup is defined, the expected local
  evidence, and an estimated run time.
- A file with the ATT&CK tactic and technique names of the ATT&CK version used by the catalog
  (the version is recorded, STD-02).
- core-api imports these files when it starts. Adding or removing a test needs no code change (MNT-02).
- Only reviewed, safe Windows tests are added (FR-ADM-25). The first release needs at least 20 enabled
  tests that cover at least 6 tactics (FR-ADM-26).

Test selection and review: Ali Baran Gündoğan. Data files: Arda Erdem. Every change here needs the
approval of the technical lead (see `.github/CODEOWNERS`).
