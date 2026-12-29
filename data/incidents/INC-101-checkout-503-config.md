# Checkout outage from a missing setting

## Summary

After a release, checkout-api returned 503 for 22 minutes and customers could not complete orders.

## Root cause

The new revision expected a PaymentGatewayUrl setting that was not added to production, so readiness probes failed.

## Resolution

Traffic was shifted back to the previous revision, which restored service in 4 minutes. The setting was added and the release redeployed.

## Follow-up actions

Validate required settings at startup in the pipeline and use a canary with 10 percent traffic before full rollout.
