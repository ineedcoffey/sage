# Contributing to SAGE

These are the working rules of Group 19 (project plan, Section 1.2).

## Branches

`main` is protected: nobody pushes to it directly. Create a branch from `main` for every change:

| Kind of change | Branch name | Example |
| --- | --- | --- |
| New feature or module work | `feature/<short-name>` | `feature/m03-enrollment` |
| Bug fix | `fix/<short-name>` | `fix/heartbeat-timezone` |
| Documentation only | `docs/<short-name>` | `docs/m07-readme` |
| Tooling, CI, dependencies | `chore/<short-name>` | `chore/update-ruff` |

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/) in English:

```
<type>(<optional scope>): <short summary in the imperative>
```

Types: `feat`, `fix`, `docs`, `test`, `ci`, `chore`, `refactor`. Examples:
`feat(m03): accept agent enrollment tokens`, `docs(web-ui): describe the dev server`.

Never commit passwords, tokens, or API keys. Only `.env.example` is in git; `.env` is ignored.

## Pull requests and reviews

1. Push your branch and open a pull request to `main`. Fill in the template.
2. CI must be green: ruff and pytest (core, reporting-service, agent), the web-ui build, and the
   Docker Compose smoke test.
3. At least **one approval** from another member is needed.
4. Changes to the critical parts (`agent/`, M7, M8, M10, `catalog/`, `.github/`) also need the
   approval of the technical lead, Ali Baran Gündoğan (see `.github/CODEOWNERS`).
5. Reviews are done within **two working days**. If a review is late, mention it in the weekly note.
6. The author merges after approval (squash merge) and deletes the branch.

## Weekly status note

Every member writes a three-line note each week in the team channel:

```
Done: what I finished this week
Next: what I will do next week
Blocked: what stops me (or "nothing")
```

Progress is tracked on the "SAGE" project board (Backlog → In progress → In review → Done).
