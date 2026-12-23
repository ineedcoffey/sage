# M13 Reporting Service

Writes the AI-assisted report from the **masked** results that SAGE Core sends. It never receives raw logs or original names.

- **SDD:** Section 4.13 (low-level design: 5.13); deployment: Section 2.7
- **Owner (project plan):** Zeynep Kara
- **Main interfaces:** `/rs/v1` REST API; `LLMProvider` interface

| File | Job |
| --- | --- |
| `main.py` | report-api: receives masked results, returns reports |
| `worker.py`, `generator.py` | report-worker: writes the reports |
| `template.py` | Builds the report; all numbers and tables come from here, never from the AI |
| `llm.py`, `prompts/v1.txt` | Asks the language model (optional) |
| `validator.py` | Rejects AI text that mentions something that is not in the results |
| `schemas.py` | The only fields that are accepted; anything else is refused |

## Develop and test

```bash
pip install -e ".[dev]"
pytest
ruff check .
```
