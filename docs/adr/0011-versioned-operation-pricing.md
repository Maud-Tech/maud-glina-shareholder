# 0011: Preço versionado e saldos materializados para operações

Status: aceito (04/12/2026)

## Contexto
O financeiro de uma operação não muda, mas seu preço pode ser reprocessado e, portanto, alterar a
quantidade. Compra, venda e resgate também precisam reservar saldo intraday antes da liquidação. O
histórico precisa continuar auditável sem obrigar toda consulta a somar todas as ordens.

## Decisão
- `Operation` guarda os dados econômicos originais e o estado corrente da ordem.
- `OperationPricing` guarda versões append-only de preço e quantidade.
- `PolicyMovement` e `PositionMovement` guardam revisões append-only dos deltas.
- `PolicyBalance` e `PositionBalance` são projeções correntes mutáveis, atualizadas na mesma
  transação dos movimentos.
- Uma reprecificação revisa os deltas, atualiza os saldos pela diferença e valida toda a sequência
  temporal afetada.
- A leitura síncrona de preço usa uma porta do módulo ligada ao cliente HTTP da gestão. Cada
  versão registra se o preço era provisório ou definitivo e se veio do fallback temporário.

## Consequências
- Reservas, liquidações, cancelamentos e reprocessamentos têm leitura corrente rápida e auditoria.
- O código precisa bloquear os saldos disputados e manter movimento e projeção na mesma transação.
- Não haverá cautelas de emissão, snapshots de saldo nem tabela de execução de reprocessamento
  nesta fase.
