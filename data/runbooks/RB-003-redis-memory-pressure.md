# Redis cache memory pressure

## Symptoms

Cache used memory above 90 percent, rising evicted_keys, falling hit rate and slower API responses.

## Diagnosis

Check `used_memory_percentage` and `evictedkeys` metrics. Sample large keys with `redis-cli --bigkeys`. Keys written without a TTL are the most common cause.

## Remediation

Set a TTL on the offending key family and delete stale keys using SCAN in batches. Never run KEYS or FLUSHALL in production. Scale the cache up one tier if usage stays above 80 percent.

## Escalation

Escalate to the Platform team if hit rate stays below 60 percent after cleanup.
