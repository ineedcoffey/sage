# Test catalog data files

The data of the test catalog (M4, SDD Section 4.4).

- `attack.yaml`: names of the ATT&CK tactics and techniques, the ATT&CK version (STD-02), and the **fixed commit**
  of the Atomic Red Team repository from which the tests were taken.
- `tests/`: **one YAML file per test** with the test GUID, technique, name, description, executor, whether
  administrator rights are needed, whether cleanup is defined, the expected local evidence, and an estimated
  run time. The commands are **not** here: the agent reads them from its local Atomic Red Team library.

core-api imports these files when it starts. Adding a test needs no code change (MNT-02). An import never
deletes a test and never changes whether it is enabled.

| Technique | Test | Changes on the machine |
| --- | --- | --- |
| T1053.005 | Scheduled task Local | Creates the task "spawn"; the cleanup deletes it |
| T1059.001 | PowerShell Invoke Known Malicious Cmdlets | None: it only writes the names of known tools |
| T1082 | System Information Discovery | None: it only reads |
| T1087.001 | Enumerate all accounts on Windows (Local) | None: it only reads |
| T1547.001 | Reg Key Run | Adds a Run key value to a program that does not exist; the cleanup deletes it |

The MVP has 5 tests. The first release needs at least 20 enabled tests that cover at least 6 tactics (FR-ADM-26).
Only reviewed, safe Windows tests are added (FR-ADM-25).

Test selection and review: Ali Baran Gündoğan. Data files: Arda Erdem. Every change here needs the
approval of the technical lead (see `.github/CODEOWNERS`).
