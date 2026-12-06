using './main.bicep'

param location = 'northeurope'
param environmentName = 'graph-mail-relay-env'
param appName = 'graph-mail-relay'
param image = 'ghcr.io/daandupau/graph-mail-relay:latest'
param graphSender = 'beheer@dufort.nl'
param graphDefaultTo = ''
param maxBodyBytes = 1048576
