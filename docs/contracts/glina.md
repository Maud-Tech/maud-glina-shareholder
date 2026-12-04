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

Resposta `201`: `operation_id`, `status`, `quantity`, `unit_price`, `price_reference_date` e
`reserved_until`. Compra nasce reservada por dez dias corridos; o prazo é configurável.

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

## Preço temporário

Enquanto a gestão não expõe sua API de preço, o adapter retorna `10`, configurável por
`MOCK_POLICY_PRICE`. A troca pelo cliente HTTP preservará a porta usada pelas regras de negócio.
