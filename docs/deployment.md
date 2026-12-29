# Deploy to Azure

> These steps have not yet been run against a live subscription. Expect to adjust model
> versions, region and quota on the first deployment.

## Prerequisites
- A subscription where you can create role assignments (Owner, or Contributor plus User Access Administrator).
- Azure OpenAI quota in the region.
- Azure CLI, Azure Developer CLI (`azd`) and Python 3.11+.

## Steps (PowerShell)

```powershell
az login
azd auth login
azd env new incident-copilot-dev
azd env set APP_API_KEY ([guid]::NewGuid().ToString("N"))
azd up
```

Then load the documents. Role assignments can take a few minutes to take effect.

```powershell
azd env get-values | Out-File .env -Encoding utf8
$env:PROFILE = "azure"
python -m copilot.ingestion --upload
python evals/run.py
```

Open the `APP_URL` output and enter the value of `APP_API_KEY` in the UI.

## Remove everything

```powershell
azd down --purge
```

## Troubleshooting
| Symptom | Likely cause |
|---|---|
| Model deployment fails | Model version not offered in the region, or no quota: override `chatModel` / `chatModelVersion` |
| 403 right after deployment | Role assignment still propagating |
| `index not found` | Ingestion has not run |
| App shows the sample page | `azd deploy` did not complete |
