# Order emails delayed by a poison message

## Summary

Confirmation emails were delayed by two hours while the orders queue grew to 80,000 messages.

## Root cause

A message with a null customer id crashed the worker and was retried repeatedly.

## Resolution

The message was dead-lettered, workers were scaled to 10 and the backlog drained in 25 minutes.

## Follow-up actions

Validate messages on receipt and alert on dead-letter count.
