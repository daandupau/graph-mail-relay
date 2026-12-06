targetScope = 'resourceGroup'

@description('Azure region')
param location string = resourceGroup().location

@description('Container Apps managed environment name')
param environmentName string

@description('Container App name')
param appName string

@description('Container image')
param image string = 'ghcr.io/daandupau/graph-mail-relay:latest'

@description('Shared mailbox UPN')
param graphSender string

@description('Optional fallback recipient')
param graphDefaultTo string = ''

@minValue(1)
param maxBodyBytes int = 1048576

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: environmentName
  location: location
  properties: {}
}

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: appName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8080
        transport: 'auto'
        ipSecurityRestrictions: [
          {
            name: 'allow-ipv4'
            action: 'Allow'
            ipAddressRange: '84.235.176.8/32'
            description: 'Allowed caller IPv4 address'
          }
          {
            name: 'allow-ipv6'
            action: 'Allow'
            ipAddressRange: '2603:c022:c003:6300:0:4907:9435:d27b/128'
            description: 'Allowed caller IPv6 address'
          }
        ]
      }
    }
    template: {
      containers: [
        {
          name: 'graph-mail-relay'
          image: image
          env: [
            {
              name: 'GRAPH_SENDER'
              value: graphSender
            }
            {
              name: 'GRAPH_DEFAULT_TO'
              value: graphDefaultTo
            }
            {
              name: 'MAX_BODY_BYTES'
              value: string(maxBodyBytes)
            }
            {
              name: 'PORT'
              value: '8080'
            }
          ]
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/health'
                port: 8080
              }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/health'
                port: 8080
              }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]
        }
      ]
      scale: {
        minReplicas: 0
        maxReplicas: 3
      }
    }
  }
}

output containerAppUrl string = 'https://${app.properties.configuration.ingress.fqdn}'
output managedIdentityPrincipalId string = app.identity.principalId
