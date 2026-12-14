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
- **Status do produto nunca vem da cópia local nem de cache:** quem vai criar operação pergunta à
  gestão na hora (`get_policy_accepting_operations`).

## Fachada
- `get_policy_by_product_code`: valida o código e devolve dados simples da apólice (cópia local).
- `find_policy_by_product_code`: só a cópia local, sem chamar a gestão; `None` se o passivo nunca
  viu o produto (consultas que não podem depender da gestão).
- `get_policy_accepting_operations`: **para criar operação.** Pergunta à gestão, na hora e sem
  cache, se o produto aceita operações; recusa com `policy_not_accepting_operations`,
  `policy_status_unavailable` ou `policy_out_of_sync`. Nunca use em liquidar ou cancelar.

## Slices
- `get_policy_accepting_operations`: confirma na gestão que o produto aceita operação nova e
  atualiza o nome da cópia local; gestão sem resposta clara conta como "não aceita".
- `sync_policy`: quando uma operação usa um `product_code` ainda ausente localmente, consulta a
  gestão e grava a identidade técnica da apólice antes de continuar.
