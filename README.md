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

## Build and deploy with GitHub Actions

The workflow at `.github/workflows/build-graph-mail-relay.yml`:

1. Builds `Dockerfile` for `linux/amd64`.
2. Publishes the image to GHCR with `latest` and commit SHA tags.
3. Authenticates to Azure using OIDC.
4. Deploys the managed environment and Container App with `main.bicep`.

Configure these GitHub Actions variables:

- `AZURE_CLIENT_ID`: OIDC application/client ID
- `AZURE_TENANT_ID`: Microsoft Entra tenant ID
- `AZURE_SUBSCRIPTION_ID`: Azure subscription ID
- `ACA_RESOURCE_GROUP`: Azure resource group name
- `GRAPH_SENDER`: shared mailbox UPN
- `ACA_LOCATION`: Azure location, for example `westeurope` (optional)
- `ACA_APP_NAME`: Container App name (optional, defaults to `graph-mail-relay`)
- `ACA_ENVIRONMENT_NAME`: managed environment name (optional)
- `GRAPH_DEFAULT_TO`: fallback recipient (optional)

Push to `main` or run **Actions > Build and deploy graph-mail-relay** manually.

## Azure Container App configuration

The deployed Container App uses its system-assigned managed identity. Grant that identity Microsoft Graph `Mail.Send` application access and Exchange send access to `GRAPH_SENDER` after deployment. The workflow summary provides the managed identity principal ID.

For a public GHCR package, no registry credentials are required. The workflow deploys:

```text
ghcr.io/daandupau/graph-mail-relay:<commit-sha>
```
