# Public API unavailable due to an expired certificate

## Summary

Partners could not connect for 50 minutes because of TLS errors.

## Root cause

Key Vault renewed the certificate but the gateway still referenced the old version.

## Resolution

The gateway was re-synced to the latest certificate version.

## Follow-up actions

Reference the certificate without a version id and alert 30 days before expiry.
