# Release 1.3

SYNTHETIC TEST DATA: names, numbers and amounts are fake. Do not use for real decisions.

- Refund API timeout changed from 10 seconds to 8 seconds.
- Payment retries changed to 3 attempts with exponential backoff.
- Refund worker interval reduced from 5 minutes to 1 minute.
