# M1 Web User Interface

React single-page application (TypeScript, Vite). nginx serves its files; after loading it talks only
to the REST API of SAGE Core (`/api/v1`). It has no business logic of its own: all checks are repeated
on the server (SEC-03).

- **SDD:** Section 4.1 (low-level design: 5.1); screens: Section 3
- **Owner (project plan):** Arda Erdem

| File | Job |
| --- | --- |
| `App.tsx` | Login state, menu, and which screen is shown (from the part of the address after `#`) |
| `api.ts` | All calls to SAGE Core and the types of their answers |
| `ui.tsx` | Badges, cards, messages, time format; `useData` loads and refreshes data |
| `Login`, `Dashboard`, `Agents`, `Catalog`, `NewAssessment`, `AssessmentPage`, `ExecutionPage` | One file per screen |
| `Markdown.tsx` | Shows a report as plain text elements; HTML in a report is never run (SEC-09) |

## Develop

```bash
npm ci
npm run dev     # http://localhost:5173, forwards /api to a core-api on localhost:8000
npm run build   # type check + production build into dist/
```
