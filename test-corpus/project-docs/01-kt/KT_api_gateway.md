# KT: API gateway

SYNTHETIC TEST DATA: names, numbers and amounts are fake. Do not use for real decisions.

## Routing
- All public traffic enters through the gateway on port 8080.
- Rate limit: 100 requests per minute per API key.

## Auth
- Clients send the header `X-Api-Key`. Keys are issued by the platform team.
