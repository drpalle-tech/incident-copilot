# Checkout API returning HTTP 503

## Symptoms

Clients receive HTTP 503 from checkout-api. Container restarts increase and readiness probes fail, often within minutes of a deployment.

## Diagnosis

Check the revision list with `az containerapp revision list -n checkout-api -g rg-shop`. Compare the error start time with the latest revision's creation time. Inspect logs with `az containerapp logs show -n checkout-api -g rg-shop --follow`. A readiness failure mentioning a missing setting points to bad configuration in the new revision.

## Remediation

If errors began with the new revision, shift all traffic back to the previous revision: `az containerapp ingress traffic set -n checkout-api -g rg-shop --revision-weight <previous-revision>=100`. Confirm the 503 rate drops within 5 minutes. Fix the configuration and redeploy.

## Escalation

Escalate to the Checkout team lead if rollback does not restore service within 15 minutes. Treat as sev1 while customers cannot pay.
