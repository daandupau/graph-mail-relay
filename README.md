# Graph mail relay

Small HTTP-to-Microsoft-Graph mail service for Azure Container Apps.

It uses Azure managed identity and calls Microsoft Graph `/sendMail`. It does not contain a Graph client secret.

## Environment

- `GRAPH_SENDER`: shared mailbox UPN, for example `authelia@dufort.nl`
- `GRAPH_DEFAULT_TO`: optional fallback recipient
- `MAX_BODY_BYTES`: optional JSON payload limit, default 1 MiB
- `PORT`: optional HTTP port, default `8080`

## API

`GET /health`

`POST /send`

```json
{
  "subject": "Authelia notification",
  "text": "Password reset requested.",
  "html": "<p>Password reset requested.</p>",
  "to": ["admin@dufort.nl"]
}
```

The container calls Graph as:

```text
POST /v1.0/users/{GRAPH_SENDER}/sendMail
```

## Azure setup

1. Create or select the Authelia shared mailbox.
2. Add Microsoft Graph application permission `Mail.Send` to an app registration and grant admin consent.
3. Enable a system-assigned managed identity on the Container App.
4. Bind that managed identity to the app registration/workload identity with the Graph `Mail.Send` application role.
5. Grant the identity Exchange send access to the shared mailbox.
6. Restrict Container App ingress by the Oracle VM public IPv4 address, or add private ingress behind a VPN.

## Build and publish with GitHub Actions

The workflow at `.github/workflows/build-graph-mail-relay.yml` builds `Dockerfile` for `linux/amd64` and pushes:

- `ghcr.io/daandupau/graph-mail-relay:latest`
- `ghcr.io/daandupau/graph-mail-relay:<commit-sha>`

Push to `main` or run the workflow manually with **Actions > Build graph-mail-relay to GHCR > Run workflow**.

## Azure Container Apps

For a public GHCR package, deploy the image directly:

```text
ghcr.io/daandupau/graph-mail-relay:latest
```

For a private GHCR package, create a GitHub PAT with `read:packages`, then configure registry credentials on the Container App using the GitHub username and PAT. In Azure CLI:

```powershell
az containerapp registry set `
  --name <container-app-name> `
  --resource-group <resource-group> `
  --server ghcr.io `
  --username daandupau `
  --password <github-pat>

az containerapp update `
  --name <container-app-name> `
  --resource-group <resource-group> `
  --image ghcr.io/daandupau/graph-mail-relay:latest
```

Prefer storing the PAT in Azure Key Vault or a Container Apps secret instead of passing it directly in scripts when possible.
