# Deployment

<!-- docfiel:begin image -->
The `Dockerfile` builds one image with the server and the web client:

1. Node 22 builds `web/`.
2. Python 3.12 and `uv` install the server's dependencies from `uv.lock`.
3. The image starts the server on the port in `PORT`, which is 8000 by default.

`/api/health` answers when the server is up.
<!-- docfiel:end image -->

<!-- docfiel:begin render -->
## Render

`render.yaml` describes a web service that uses that image. In the Render dashboard, create a Blueprint from the repo and fill in the variables it asks for.

- It uses the `starter` plan.
- Every push to `main` deploys again.
- Render checks `/api/health`.

The blueprint asks only for `PEY_API_KEY`, `PEY_WEBHOOK_SECRET`, `PEY_BASE_URL`, `DATABASE_URL` and `DEMO_MODE`. Add the rest you need by hand from the [configuration guide](configuration.md).
<!-- docfiel:end render -->

<!-- docfiel:begin before-opening -->
## Before you open it to customers

- **Keep the data.** The default database is a file inside the container, and the blueprint declares no disk. A new deployment starts with an empty one.
- **Close the staff routes.** Set `STAFF_AUTH` and `SESSION_SECRET`.
- **Send real codes.** Configure WhatsApp and its template, or the server accepts a simulated code.
- **Register the webhooks.** pey calls `/webhooks/pey/{negocio_id}`, with the number of the business, and Meta calls `/webhooks/whatsapp`.
- **Run one copy.** The scheduled jobs and the live updates belong to each process: see the [architecture guide](architecture.md).
<!-- docfiel:end before-opening -->
