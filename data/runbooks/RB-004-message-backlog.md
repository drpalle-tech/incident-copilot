# Service Bus queue backlog

## Symptoms

Active message count on the orders queue keeps growing and order confirmation emails arrive late.

## Diagnosis

Compare incoming and completed message rates. Check the dead-letter queue. A consumer that fails on one malformed message and keeps retrying blocks throughput.

## Remediation

Scale the order-worker replicas up to a maximum of 10. Move poison messages to the dead-letter queue and replay them after the fix.

## Escalation

Escalate to the Orders team if the backlog is above 50,000 messages or older than 30 minutes.
