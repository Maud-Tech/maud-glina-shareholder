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

`product_code` é o código de 12 dígitos do produto na gestão. Se a identidade da apólice ainda
não existir no passivo, ela é consultada no Management e sincronizada automaticamente; a Glina
não envia UUID de apólice.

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
a versão de maior número é a vigente. `policy_id` é o UUID da apólice no Management, igual ao
campo de mesmo nome em `/products`; o UUID interno do Shareholder nunca é exposto. Para de-para
entre sistemas, a chave canônica e estável é `product_code`.

## Consultar posição do cliente

`GET /api/v1/positions?customer_external_reference=glina-cus-000123&start_date=2026-12-01&end_date=2026-12-08`

Os três parâmetros são obrigatórios. O período é inclusivo, pode ser um dia só (início = fim) e é
limitado a 366 dias. Devolve uma linha por dia e por apólice, em ordem de data e `product_code`.
Toda apólice em que o cliente já teve movimento até o fim do período aparece em todos os dias, com
zero quando não há nada.

```json
[
  {
    "position_id": "9b1c2d3e-0000-4000-8000-000000000001",
    "position_date": "2026-12-01",
    "customer_external_reference": "glina-cus-000123",
    "product_code": "202612000001",
    "policy_name": "Apólice A",
    "quantity": "3.12345678",
    "reserved_quantity": "0.00000000",
    "available_quantity": "3.12345678",
    "unit_price": "10.123456789012",
    "currency": "USD",
    "price_reference_date": "2026-12-01",
    "price_status": "FINAL",
    "is_default_price": false,
    "market_value": "31.62017974467656090136"
  }
]
```

- A quantidade é a do **fim do dia (UTC)**: soma dos movimentos até a meia-noite, já com as
  reprecificações. `available_quantity` = `quantity` − `reserved_quantity`.
- `position_id` é o id da posição do cliente naquela apólice; é o mesmo em todos os dias.
- O preço de cada dia vem da gestão, numa chamada só por apólice para o período inteiro (seção
  abaixo); quando é o fallback, `is_default_price=true`.
- `market_value` = `quantity` × `unit_price`, **exato**: 20 casas decimais, sem arredondar.
- Cliente desconhecido: `404 customer_not_found`. Período invertido: `400 invalid_date_range`.
  Mais de 366 dias: `400 date_range_too_large`. Gestão sem preço ou fora do ar:
  `503 price_unavailable`.

## Consultar saldo disponível do produto

`GET /api/v1/products/202612000001/balance`

Resposta `200`:

```json
{
  "product_code": "202612000001",
  "issued_quantity": "1000.00000000",
  "glina_quantity": "700.00000000",
  "reserved_quantity": "100.00000000",
  "available_quantity": "600.00000000"
}
```

`available_quantity` é o estoque que ainda pode ser vendido: `glina_quantity` menos
`reserved_quantity`. Apólice existente sem movimentação devolve todas as quantidades zeradas;
código desconhecido retorna `404 policy_not_found`.

## Consultar o que está em aberto no produto

`GET /api/v1/products/202612000001/open-items`

Resposta `200`:

```json
{
  "product_code": "202612000001",
  "has_open_items": true,
  "pending_operations": {
    "count": 1,
    "operation_ids": ["c7a1e5f0-2b4d-4e6a-9c38-1d2e3f4a5b6c"]
  },
  "customer_positions": {
    "customers": 3,
    "quantity": "150.00000000",
    "reserved_quantity": "10.00000000"
  },
  "glina_inventory": {"quantity": "700.00000000"}
}
```

- Diz o que impede suspender, encerrar ou vencer a apólice: operações aguardando liquidação
  (`RESERVED`, de qualquer tipo), clientes com quantidade ou reserva maior que zero e estoque da
  Glina. As três partes vêm sempre; `has_open_items=true` se qualquer uma não estiver zerada.
- Usada pela gestão antes de inativar, encerrar ou expirar (ADR 0012) e pela Glina, pelo Gateway.
- Produto que o passivo nunca viu: tudo zerado. Código fora do formato: `422 product_code_invalid`.

## Produto que aceita operações

Antes de criar qualquer operação, o Shareholder pergunta à gestão, **na hora e sem cache**, se o
produto aceita operações:

`GET {MANAGEMENT_API_URL}/api/v1/products?code=<product_code>` → `accepts_operations` e
`operation_blockers`.

- `accepts_operations=true`: segue. O nome da apólice na cópia local é atualizado.
- Qualquer outra resposta (inclusive o campo ausente): `422 policy_not_accepting_operations`,
  com os motivos da gestão na `message` (ex.: `product_not_active`, `policy_expired`,
  `policy_not_in_force`, `mandate_not_in_force`, `active_account_missing`).
- Gestão fora do ar ou com resposta inválida: `422 policy_status_unavailable`. Nada é gravado.
- A gestão devolveu outra apólice ou outra moeda para o mesmo código:
  `422 policy_out_of_sync` (a cópia local não é trocada sozinha; avisar a Maud).
- Liquidar e cancelar uma operação que já existe **não** consultam a gestão.

## Preço da gestão

Antes de criar a operação, o Shareholder consulta:

`GET {MANAGEMENT_API_URL}/api/v1/products/{product_code}/price?on=<data>&currency=<moeda>`

com `X-Api-Key`. `PRELIMINARY` e `FINAL` são aceitos e gravados em `OperationPricing` junto de
`is_default`. O fallback `10` pertence temporariamente ao Management e sempre chega marcado como
`PRELIMINARY` e `is_default=true`; não há fallback silencioso para erro de rede ou contrato.
`unit_price` chega como texto JSON com exatamente 12 casas decimais.

Para a posição do cliente, o Shareholder pede o período inteiro de uma vez, uma chamada por apólice:

`GET {MANAGEMENT_API_URL}/api/v1/policies/{product_code}/daily-prices?start_date=<início>&end_date=<fim>&currency=<moeda>`

A resposta traz um preço por dia, com a mesma regra da consulta de um dia (inclusive o fallback).
Faltar, sobrar ou repetir dia, moeda divergente ou preço inválido recusam a resposta inteira
(`503 price_unavailable` na posição). Nunca peça um dia por vez para um período: um ano com três
apólices virava ~1.100 chamadas.
