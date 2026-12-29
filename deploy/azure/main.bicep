@description('Azure region for all Industrial KG Fabric resources.')
param location string = resourceGroup().location

@description('Environment tag (dev, staging, prod).')
@allowed([
  'dev'
  'staging'
  'prod'
])
param environment string = 'dev'

@description('Container image for the FastAPI/MCP Knowledge Fabric service.')
param containerImage string = 'ghcr.io/neurozeljko-kg/industrial-energy-cco-lpg-fabric:1.1.0'

@description('Neo4j AuraDB / Bolt URI (injected at deploy time).')
param neo4jUri string

@description('Neo4j username.')
param neo4jUsername string = 'neo4j'

@secure()
@description('Neo4j password stored as a Container App secret.')
param neo4jPassword string

@secure()
@description('JWT signing secret for RBAC token verification.')
param jwtSecretKey string

@description('Optional Apache Jena Fuseki URL.')
param fusekiUrl string = 'http://industrial-fuseki:3030'

var namePrefix = 'indkg-${environment}'
var kvName = 'kv-${take(uniqueString(resourceGroup().id, environment), 14)}'

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: '${namePrefix}-logs'
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-02-01' = {
  name: kvName
  location: location
  properties: {
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enabledForTemplateDeployment: false
    publicNetworkAccess: 'Disabled'
    sku: {
      family: 'A'
      name: 'standard'
    }
  }
}

resource containerEnv 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: '${namePrefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

resource apiApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${namePrefix}-api'
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: containerEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
      }
      secrets: [
        {
          name: 'neo4j-password'
          value: neo4jPassword
        }
        {
          name: 'jwt-secret-key'
          value: jwtSecretKey
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'industrial-kg-api'
          image: containerImage
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            {
              name: 'NEO4J_URI'
              value: neo4jUri
            }
            {
              name: 'NEO4J_USERNAME'
              value: neo4jUsername
            }
            {
              name: 'NEO4J_PASSWORD'
              secretRef: 'neo4j-password'
            }
            {
              name: 'JWT_SECRET_KEY'
              secretRef: 'jwt-secret-key'
            }
            {
              name: 'FUSEKI_URL'
              value: fusekiUrl
            }
            {
              name: 'FUSEKI_DATASET'
              value: 'industrial_kg'
            }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/health'
                port: 8000
              }
              initialDelaySeconds: 15
              periodSeconds: 20
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/health'
                port: 8000
              }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]
        }
      ]
      scale: {
        minReplicas: environment == 'prod' ? 2 : 1
        maxReplicas: environment == 'prod' ? 6 : 2
      }
    }
  }
}

output apiFqdn string = apiApp.properties.configuration.ingress.fqdn
output keyVaultUri string = keyVault.properties.vaultUri
output managedIdentityPrincipalId string = apiApp.identity.principalId