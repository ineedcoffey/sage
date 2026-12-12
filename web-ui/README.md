# M1 Web User Interface

React single-page application (TypeScript, Vite). nginx serves its files; after loading it talks only
to the REST API of SAGE Core (`/api/v1`). It has no business logic of its own: all checks are repeated
on the server (SEC-03).

- **SDD:** Section 4.1 (low-level design: 5.1); screens: Section 3
- **Owner (project plan):** Arda Erdem
- **Main interfaces:** REST API `/api/v1` of SAGE Core

## Running skeleton

One page, "SAGE – running skeleton", with two cards that show the health of core-api
(`/api/v1/health`) and of the Reporting Service (`/rs/v1/health`). The cards refresh every 5 seconds.

## Develop

```bash
npm ci
npm run dev     # http://localhost:5173, forwards /api to a core-api on localhost:8000
npm run build   # type check + production build into dist/
```

`VITE_REPORTING_URL` (build time) sets the address of the Reporting Service; default `http://localhost:8081`.
