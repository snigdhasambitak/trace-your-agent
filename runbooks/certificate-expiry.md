# TLS certificate about to expire

Alert: `CertificateExpiresSoon`, less than 14 days left.

1. Find the certificate: `kubectl get certificate -A`.
2. Check why renewal failed: `kubectl describe certificaterequest -n <namespace>`.
3. A failed DNS-01 challenge usually means the DNS credentials expired. Rotate them.
4. Force a renewal with `cmctl renew <name> -n <namespace>` and confirm the new expiry date.
