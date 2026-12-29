# Database connection pool exhaustion

## Symptoms

Services log 'Timeout expired. The timeout period elapsed prior to obtaining a connection from the pool'. Payment requests time out while database CPU stays low.

## Diagnosis

Query `sys.dm_exec_sessions` grouped by program_name to find which service holds the most sessions. Check for long-running transactions in `sys.dm_tran_active_transactions`. A recent deployment that opens connections without disposing them is the usual cause.

## Remediation

Restart the leaking service to release connections as a short-term fix. Roll back the release that introduced the leak. Do not simply raise Max Pool Size above 200, because that moves the exhaustion to the database.

## Escalation

Escalate to the Payments on-call if payment failures exceed 2 percent for more than 10 minutes.
