# TLS certificate expiry

## Symptoms

Clients report certificate errors or handshake failures on a public endpoint.

## Diagnosis

Run `openssl s_client -connect <host>:443 -servername <host>` and read the notAfter date. Check the certificate's auto-rotation status in Key Vault.

## Remediation

Renew the certificate in Key Vault, then restart or re-sync the gateway so it picks up the new version. Verify with openssl again.

## Escalation

Escalate to the Security team if the issuing authority rejects the renewal.
