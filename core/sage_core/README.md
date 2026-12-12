# sage_core packages

Each SAGE Core module (SDD Section 4) is a Python package with three parts:
a router (REST endpoints), a service (business rules), and repositories
(database access with SQLAlchemy). Routers call only services; services call
repositories and the services of other modules, never their repositories.

M1 is in `web-ui/`, M12 in `agent/`, and M13 in `reporting-service/`.
