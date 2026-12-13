# API reference

SYNTHETIC TEST DATA: names, numbers and amounts are fake. Do not use for real decisions.

## POST /v1/payments
Creates a payment. Body: amount, currency, merchant_id.

## POST /v1/refunds
Requests a refund for a payment id.

## GET /v1/status/{id}
Returns the current status of a payment or refund.

All endpoints require the `X-Api-Key` header.
