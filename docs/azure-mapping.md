# Azure mapping and trade-offs

## Azure OpenAI
- Called through the v1 endpoint (`/openai/v1/`) with Entra ID tokens; no `api-version` to maintain.
- Model names and versions are Bicep parameters, because models retire. Check availability in your region before deploying.
- `GlobalStandard` deployments give the most quota but may process data outside the region. Use Standard or Data Zone for residency requirements.
- Throttling (429) is handled by SDK retries honouring `Retry-After`. At scale, add provisioned throughput or several deployments behind API Management.

## Azure AI Search
- Hybrid query: keyword search catches exact error strings and ids, vectors catch paraphrases, the semantic ranker reorders the merged list.
- Filtering on `source` gives each parallel branch its own result set.
- The app identity has read-only access; only ingestion can write.
- Changing the embedding model changes vector dimensions, so build a new index and switch to it.

## Cosmos DB as checkpointer
- Serverless suits spiky, low volume traffic. Items are partitioned per conversation and expire after 30 days.
- It has its own data-plane RBAC (`sqlRoleAssignments`), which Azure RBAC does not cover.

## Content Safety
- Prompt Shields checks the user prompt, and retrieved documents in batches of five.
- If the service fails, the request fails. That trades availability for safety.
- Azure OpenAI's built-in content filter also applies.

## Container Apps, and the alternatives
- Chosen over AKS (no cluster to run) and Functions (long streaming responses fit a web server better).
- `minReplicas: 0` saves money and adds a cold start. Set 1 for an on-call tool.
- Microsoft Foundry can also host LangGraph agents. This project keeps its own API so the hosting layer stays visible and portable.

## Cost drivers
AI Search Basic and Container Registry bill while they exist, used or not. Models, Cosmos DB and
Container Apps mostly bill by use. Run `azd down --purge` when you finish a demo, and check current
prices in the Azure pricing calculator.
