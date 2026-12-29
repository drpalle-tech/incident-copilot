targetScope = 'subscription'

@minLength(1)
@maxLength(32)
param environmentName string
param location string
@description('Object id of the user who runs ingestion. azd fills this in.')
param principalId string = ''
@secure()
@minLength(16)
param apiKey string
@description('Set by azd after the first deployment so re-provisioning keeps the running image.')
param containerImage string = ''
param chatModel string = 'gpt-5-mini'
param chatModelVersion string = '2025-08-07'
param embedModel string = 'text-embedding-3-small'
param embedModelVersion string = '1'

var tags = { 'azd-env-name': environmentName }
var token = uniqueString(subscription().id, environmentName, location)

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${environmentName}'
  location: location
  tags: tags
}

module platform 'modules/platform.bicep' = {
  scope: rg
  name: 'platform'
  params: { location: location, token: token, tags: tags, apiKey: apiKey }
}

module ai 'modules/ai.bicep' = {
  scope: rg
  name: 'ai'
  params: {
    location: location
    token: token
    tags: tags
    appPrincipalId: platform.outputs.identityPrincipalId
    deployerPrincipalId: principalId
    chatModel: chatModel
    chatModelVersion: chatModelVersion
    embedModel: embedModel
    embedModelVersion: embedModelVersion
  }
}

module data 'modules/data.bicep' = {
  scope: rg
  name: 'data'
  params: {
    location: location
    token: token
    tags: tags
    appPrincipalId: platform.outputs.identityPrincipalId
    deployerPrincipalId: principalId
  }
}

module app 'modules/app.bicep' = {
  scope: rg
  name: 'app'
  params: {
    location: location
    token: token
    tags: tags
    identityId: platform.outputs.identityId
    identityClientId: platform.outputs.identityClientId
    registryServer: platform.outputs.registryServer
    logWorkspaceName: platform.outputs.logWorkspaceName
    apiKeySecretUri: platform.outputs.apiKeySecretUri
    containerImage: containerImage
    env: {
      PROFILE: 'azure'
      AZURE_OPENAI_ENDPOINT: ai.outputs.openAiEndpoint
      AZURE_OPENAI_CHAT_DEPLOYMENT: ai.outputs.chatDeployment
      AZURE_OPENAI_EMBED_DEPLOYMENT: ai.outputs.embedDeployment
      AZURE_SEARCH_ENDPOINT: ai.outputs.searchEndpoint
      AZURE_CONTENT_SAFETY_ENDPOINT: ai.outputs.contentSafetyEndpoint
      COSMOSDB_ENDPOINT: data.outputs.cosmosEndpoint
      APPLICATIONINSIGHTS_CONNECTION_STRING: platform.outputs.appInsightsConnectionString
    }
  }
}

output AZURE_CONTAINER_REGISTRY_ENDPOINT string = platform.outputs.registryServer
output AZURE_RESOURCE_GROUP string = rg.name
output AZURE_OPENAI_ENDPOINT string = ai.outputs.openAiEndpoint
output AZURE_OPENAI_CHAT_DEPLOYMENT string = ai.outputs.chatDeployment
output AZURE_OPENAI_EMBED_DEPLOYMENT string = ai.outputs.embedDeployment
output AZURE_SEARCH_ENDPOINT string = ai.outputs.searchEndpoint
output AZURE_STORAGE_ACCOUNT_URL string = data.outputs.storageUrl
output COSMOSDB_ENDPOINT string = data.outputs.cosmosEndpoint
output APP_URL string = app.outputs.url
