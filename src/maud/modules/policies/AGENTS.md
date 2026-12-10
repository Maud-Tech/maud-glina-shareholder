# policies: identidade sincronizada das apólices

Responsável por uma linha por apólice, sincronizada da gestão. Operações localizam a apólice pelo
`product_code` compartilhado; o UUID da gestão continua guardado para integração técnica.

Não faz: preço, quantidade emitida, estoque da Glina, posição ou movimentos. Tudo isso é do módulo
`operations`.

## Invariantes
- `id` é UUID local; `management_policy_id` e `product_code` são únicos.
- `product_code` tem exatamente 12 dígitos: `YYYYMM` + sequência mensal de seis dígitos.
- `name` é separado do código e `currency` tem três letras maiúsculas.
- Tudo vem pela API de leitura da gestão, nunca pelo banco dela.
- Admin somente leitura.

## Fachada
- `get_policy_by_product_code`: valida o código e devolve dados simples da apólice.

## Slices
- `sync_policy`: quando uma operação usa um `product_code` ainda ausente localmente, consulta a
  gestão e grava a identidade técnica da apólice antes de continuar.
