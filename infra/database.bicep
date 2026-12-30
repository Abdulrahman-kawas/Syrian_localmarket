// PostgreSQL 16 with PostGIS, without a public address.
param location string
param prefix string
param subnetId string
param zoneId string
@secure()
param password string
param highAvailability bool

resource server 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: '${prefix}-db-${uniqueString(resourceGroup().id)}'
  location: location
  sku: { name: 'Standard_D2ds_v5', tier: 'GeneralPurpose' }
  properties: {
    version: '16'
    administratorLogin: 'market'
    administratorLoginPassword: password
    storage: { storageSizeGB: 64, autoGrow: 'Enabled' }
    backup: { backupRetentionDays: 14, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: highAvailability ? 'ZoneRedundant' : 'Disabled' }
    network: {
      delegatedSubnetResourceId: subnetId
      privateDnsZoneArmResourceId: zoneId
      publicNetworkAccess: 'Disabled'
    }
  }

  resource extensions 'configurations' = {
    name: 'azure.extensions'
    properties: { value: 'POSTGIS,BTREE_GIST', source: 'user-override' }
  }

  resource database 'databases' = {
    name: 'market'
    properties: { charset: 'UTF8' }
    dependsOn: [extensions]
  }
}

output host string = server.properties.fullyQualifiedDomainName
