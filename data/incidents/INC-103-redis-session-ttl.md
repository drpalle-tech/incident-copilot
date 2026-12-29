# Redis evictions from sessions without TTL

## Summary

Login sessions were dropped and latency rose as Redis reached 97 percent memory.

## Root cause

A change stored session objects without an expiry, so memory grew for three days.

## Resolution

A 30 minute TTL was added and stale keys were removed with SCAN in batches.

## Follow-up actions

Add an alert at 80 percent memory and review every cache write for a TTL.
