# Elevated API latency

## Symptoms

p95 latency above 2 seconds with normal error rate.

## Diagnosis

Use Application Insights end-to-end transaction view to find the slowest dependency. Separate database, cache and third-party call time.

## Remediation

If one dependency dominates, follow its runbook. If CPU is above 80 percent on all replicas, raise the replica count.

## Escalation

Escalate to the owning team of the slow dependency after 20 minutes.
