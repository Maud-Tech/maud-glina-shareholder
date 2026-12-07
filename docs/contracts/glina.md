# Contrato do Gateway Glina

Todas as rotas abaixo exigem `X-Api-Key` e `Idempotency-Key`.

## Criar operação

`POST /api/v1/operations`

```json
{
  "customer_type": "CLIENT",
  "customer_external_reference": "glina-cus-000123",
  "product_code": "202612000001",
  "operation_type": 2,
  "amount": "1000.00",
  "currency": "USD"
}
```

Para a Glina, `customer_type` é `GLINA` e `customer_external_reference` é `null`. Aporte aceita
somente Glina; compra e venda aceitam somente cliente; resgate aceita ambos.

Resposta `201`: `operation_id`, `status`, `quantity`, `unit_price`, `price_reference_date`,
`price_status`, `is_default_price` e `reserved_until`. Compra nasce reservada por dez dias
corridos; o prazo é configurável.

## Liquidar ou cancelar

`POST /api/v1/operations/{operation_id}/status`

Liquidação:

```json
{
  "action": 1,
  "paid_amount": "1000.00",
  "currency": "USD",
  "paid_at": "2026-12-04T14:20:00Z",
  "payment_reference": "glina-pay-000555"
}
```

Cancelamento:

```json
{
  "action": 0,
  "reason": "Cliente desistiu"
}
```

Financeiro e moeda da liquidação devem ser iguais aos originais. Estados finais não mudam.

## Consultar operações

`GET /api/v1/operations?start_date=2026-12-01&end_date=2026-12-31`

O período é obrigatório, inclusivo sobre `trade_date` e limitado a 366 dias. Filtros opcionais:
`customer_external_reference`, `product_code` e `status` (`RESERVED`, `SETTLED`, `CANCELED` ou
`EXPIRED`). Cada item devolve todos os dados da operação e `pricing_versions` em ordem crescente;
a versão de maior número é a vigente.

## Preço da gestão

Antes de criar a operação, o Shareholder consulta:

`GET {MANAGEMENT_API_URL}/api/v1/policies/{product_code}/price?on=<data>&currency=<moeda>`

com `X-Api-Key`. `PRELIMINARY` e `FINAL` são aceitos e gravados em `OperationPricing` junto de
`is_default`. O fallback `10` pertence temporariamente ao Management e sempre chega marcado como
`PRELIMINARY` e `is_default=true`; não há fallback silencioso para erro de rede ou contrato.
`unit_price` chega como texto JSON com exatamente 12 casas decimais.
