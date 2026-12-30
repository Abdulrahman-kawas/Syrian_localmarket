// The backend on Azure Container Apps: api and worker from one image, PostgreSQL in a
// private network, public pictures in Blob Storage, logs in Log Analytics.
//
//   az deployment group create -g <group> -f infra/main.bicep -p infra/production.bicepparam
//
// One of several possible homes: the same image runs wherever containers run
// (docs/OPERATIONS.md). Compiled by CI; never deployed so far.

param location string = resourceGroup().location
@minLength(3)
@maxLength(11)
@description('Lower-case letters and digits, start of every name.')
param prefix string
@allowed(['staging', 'production'])
param appEnv string
@description('The backend image with an exact tag, never "latest".')
param image string
@description('Host names of the API, separated by commas.')
param allowedHosts string
@description('Origin of the admin web, e.g. https://admin.example.com')
param corsOrigins string
param emailFrom string
param highAvailability bool = appEnv == 'production'
param maxApiReplicas int = 6

@secure()
param databasePassword string
@secure()
param jwtSecretKey string
@secure()
param proofPepper string
@secure()
param qrSigningKey string
@secure()
@description('Azure Communication Services, for the codes by e-mail.')
param acsConnectionString string

module network 'network.bicep' = {
  name: 'network'
  params: { location: location, prefix: prefix }
}

module database 'database.bicep' = {
  name: 'database'
  params: {
    location: location
    prefix: prefix
    subnetId: network.outputs.databaseSubnetId
    zoneId: network.outputs.databaseZoneId
    password: databasePassword
    highAvailability: highAvailability
  }
}

resource storage 'Microsoft.Storage/storageAccounts@2024-01-01' = {
  name: '${prefix}${take(uniqueString(resourceGroup().id), 11)}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_ZRS' }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    // Pictures of food are public. Names are random and folders cannot be listed.
    allowBlobPublicAccess: true
  }

  resource blobs 'blobServices' = {
    name: 'default'

    resource media 'containers' = {
      name: 'media'
      properties: { publicAccess: 'Blob' }
    }
  }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs'
  location: location
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: 30 }
}

resource apps 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-apps'
  location: location
  properties: {
    vnetConfiguration: { infrastructureSubnetId: network.outputs.appsSubnetId }
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }]
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

var secrets = [
  {
    name: 'database-url'
    value: 'postgresql://market:${uriComponent(databasePassword)}@${database.outputs.host}:5432/market?sslmode=require'
  }
  { name: 'jwt-secret-key', value: jwtSecretKey }
  { name: 'proof-pepper', value: proofPepper }
  { name: 'qr-signing-key', value: qrSigningKey }
  { name: 'acs-connection-string', value: acsConnectionString }
  {
    name: 'storage-connection-string'
    value: 'DefaultEndpointsProtocol=https;AccountName=${storage.name};AccountKey=${storage.listKeys().keys[0].value};EndpointSuffix=${environment().suffixes.storage}'
  }
]

var settings = [
  { name: 'APP_ENV', value: appEnv }
  { name: 'ALLOWED_HOSTS', value: allowedHosts }
  { name: 'CORS_ORIGINS', value: corsOrigins }
  { name: 'TRUSTED_PROXY_HOPS', value: '1' }
  { name: 'DATABASE_URL', secretRef: 'database-url' }
  { name: 'JWT_SECRET_KEY', secretRef: 'jwt-secret-key' }
  { name: 'PROOF_PEPPER', secretRef: 'proof-pepper' }
  { name: 'QR_SIGNING_KEY', secretRef: 'qr-signing-key' }
  { name: 'EMAIL_PROVIDER', value: 'acs' }
  { name: 'EMAIL_FROM', value: emailFrom }
  { name: 'ACS_CONNECTION_STRING', secretRef: 'acs-connection-string' }
  { name: 'STORAGE_PROVIDER', value: 'azure' }
  { name: 'AZURE_STORAGE_CONNECTION_STRING', secretRef: 'storage-connection-string' }
]

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-api'
  location: location
  properties: {
    environmentId: apps.id
    workloadProfileName: 'Consumption'
    configuration: {
      secrets: secrets
      ingress: { external: true, targetPort: 8000, allowInsecure: false }
    }
    template: {
      containers: [
        {
          name: 'api'
          image: image
          args: ['api']
          resources: { cpu: json('1.0'), memory: '2Gi' }
          env: settings
          probes: [
            {
              type: 'Startup'
              httpGet: { path: '/health/live', port: 8000 }
              periodSeconds: 5
              failureThreshold: 60 // migrations run before the first answer
            }
            { type: 'Liveness', httpGet: { path: '/health/live', port: 8000 } }
            { type: 'Readiness', httpGet: { path: '/health/ready', port: 8000 } }
          ]
        }
      ]
      // Never zero: a cold start would greet the first person of the day.
      scale: {
        minReplicas: appEnv == 'production' ? 2 : 1
        maxReplicas: maxApiReplicas
        rules: [{ name: 'http', http: { metadata: { concurrentRequests: '40' } } }]
      }
    }
  }
}

resource worker 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-worker'
  location: location
  properties: {
    environmentId: apps.id
    workloadProfileName: 'Consumption'
    configuration: { secrets: secrets }
    template: {
      containers: [
        {
          name: 'worker'
          image: image
          args: ['worker']
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: settings
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
}

// No secret is an output: outputs stay readable in the deployment history.
output apiHost string = api.properties.configuration.ingress.fqdn
