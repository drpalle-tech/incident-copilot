# Payment timeouts from a connection leak

## Summary

Payment requests timed out for 35 minutes with low database CPU.

## Root cause

A refund code path opened a SQL connection without disposing it, exhausting the pool.

## Resolution

The service was restarted, then the release was rolled back. The connection was wrapped in a using block.

## Follow-up actions

Add an alert on pool usage above 80 percent and a load test for the refund path.
