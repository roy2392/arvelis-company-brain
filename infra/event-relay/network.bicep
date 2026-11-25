param location string
param suffix string
param storageId string
param vaultId string

resource vnet 'Microsoft.Network/virtualNetworks@2024-01-01' = {
  name: 'vnet-arvelis-relay-${suffix}'
  location: location
  properties: {
    addressSpace: { addressPrefixes: ['10.114.0.0/16'] }
    subnets: [
      { name: 'functions', properties: { addressPrefix: '10.114.0.0/24', delegations: [
        { name: 'flex', properties: { serviceName: 'Microsoft.App/environments' } }
      ] } }
      { name: 'private-endpoints', properties: { addressPrefix: '10.114.1.0/24', privateEndpointNetworkPolicies: 'Disabled' } }
    ]
  }
}
resource blobZone 'Microsoft.Network/privateDnsZones@2020-06-01' existing = {
  name: 'privatelink.blob.${environment().suffixes.storage}'
}
resource queueZone 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.queue.${environment().suffixes.storage}'
  location: 'global'
}
resource vaultZone 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.vaultcore.azure.net'
  location: 'global'
}
var endpoints = [
  { group: 'blob', target: storageId, zoneId: blobZone.id, zoneName: blobZone.name }
  { group: 'queue', target: storageId, zoneId: queueZone.id, zoneName: queueZone.name }
  { group: 'vault', target: vaultId, zoneId: vaultZone.id, zoneName: vaultZone.name }
]
resource links 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = [for endpoint in endpoints: {
  name: '${endpoint.zoneName}/arvelis-relay-${suffix}'
  location: 'global'
  properties: { registrationEnabled: false, virtualNetwork: { id: vnet.id } }
}]
resource privateEndpoints 'Microsoft.Network/privateEndpoints@2024-01-01' = [for endpoint in endpoints: {
  name: 'pe-arvelis-relay-${endpoint.group}-${suffix}'
  location: location
  properties: {
    subnet: { id: '${vnet.id}/subnets/private-endpoints' }
    privateLinkServiceConnections: [
      { name: endpoint.group, properties: { privateLinkServiceId: endpoint.target, groupIds: [endpoint.group] } }
    ]
  }
}]
resource dnsGroups 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-01-01' = [for (endpoint, i) in endpoints: {
  parent: privateEndpoints[i]
  name: 'default'
  properties: { privateDnsZoneConfigs: [{ name: endpoint.group, properties: { privateDnsZoneId: endpoint.zoneId } }] }
}]
output subnetId string = '${vnet.id}/subnets/functions'
