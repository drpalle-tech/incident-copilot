// Azure OpenAI, AI Search and Content Safety. Entra ID only: local (key) auth is disabled.
param location string
param token string
param tags object
param appPrincipalId string
param deployerPrincipalId string
param chatModel string
param chatModelVersion string
param embedModel string
param embedModelVersion string

var openAiUser = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
var cognitiveUser = 'a97b65f3-24c7-4388-baec-2e87135dc908'
var searchReader = '1407120a-92aa-4202-b7e9-c0e197c71c8f'
var searchContributor = '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
var searchServiceContributor = '7ca78c08-252a-4471-8644-bb5ff32d4ba0'

resource openai 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: 'oai-${token}'
  location: location
  tags: tags
  kind: 'OpenAI'
  sku: { name: 'S0' }
  properties: { customSubDomainName: 'oai-${token}', disableLocalAuth: true }
}

resource chat 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: openai
  name: chatModel
  sku: { name: 'GlobalStandard', capacity: 30 }
  properties: { model: { format: 'OpenAI', name: chatModel, version: chatModelVersion } }
}

resource embed 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: openai
  name: embedModel
  dependsOn: [chat] // deployments on one account must be created one at a time
  sku: { name: 'GlobalStandard', capacity: 30 }
  properties: { model: { format: 'OpenAI', name: embedModel, version: embedModelVersion } }
}

resource safety 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: 'cs-${token}'
  location: location
  tags: tags
  kind: 'ContentSafety'
  sku: { name: 'S0' }
  properties: { customSubDomainName: 'cs-${token}', disableLocalAuth: true }
}

resource search 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: 'srch-${token}'
  location: location
  tags: tags
  sku: { name: 'basic' }
  properties: { disableLocalAuth: true, semanticSearch: 'free' }
}

resource appOpenAi 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: openai
  name: guid(openai.id, appPrincipalId, openAiUser)
  properties: {
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', openAiUser)
  }
}

resource appSafety 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: safety
  name: guid(safety.id, appPrincipalId, cognitiveUser)
  properties: {
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', cognitiveUser)
  }
}

// The running app can only read the index; only the person running ingestion can change it
resource appSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, appPrincipalId, searchReader)
  properties: {
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', searchReader)
  }
}

resource devOpenAi 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(deployerPrincipalId)) {
  scope: openai
  name: guid(openai.id, deployerPrincipalId, openAiUser)
  properties: {
    principalId: deployerPrincipalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', openAiUser)
  }
}

resource devSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in [searchContributor, searchServiceContributor]: if (!empty(deployerPrincipalId)) {
    scope: search
    name: guid(search.id, deployerPrincipalId, role)
    properties: {
      principalId: deployerPrincipalId
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role)
    }
  }
]

output openAiEndpoint string = openai.properties.endpoint
output chatDeployment string = chat.name
output embedDeployment string = embed.name
output contentSafetyEndpoint string = safety.properties.endpoint
output searchEndpoint string = 'https://${search.name}.search.windows.net'
