# Contrato interno com o Management

O Shareholder entrega ao Management somente aportes e resgates depois da liquidação. O fato é
gravado no outbox na mesma transação da liquidação e o worker tenta novamente quando há falha de
rede; compras e vendas secundárias não entram nesse fluxo.

`POST /api/v1/capital-movements/settled`, autenticado por `X-Api-Key`, recebe
`operation_id`, `product_code`, `operation_type` (`CONTRIBUTION` ou `REDEMPTION`), `paid_amount`,
`currency`, `paid_at` e `payment_reference`. A `Idempotency-Key` é o próprio `operation_id`.

Uma resposta 2xx confirma a preservação do movimento, mesmo quando o Management devolve
`status=PENDING`; erros HTTP, conexão e timeout mantêm o evento no outbox para retentativa.

Configuração: `MANAGEMENT_API_URL`, `MANAGEMENT_API_KEY` e
`MANAGEMENT_API_TIMEOUT_SECONDS`.
