# operations: ordens, saldos e movimentos

Responsável por criar, reservar, liquidar, cancelar, expirar e reprecificar operações; também é
dono dos saldos correntes da apólice e das posições dos clientes.

Depende de `customers` e `policies` somente pelas fachadas `api.py`. O preço vem da gestão pela
porta `PriceReader`, ligada em `config/` ao cliente HTTP em `integration/`. A precificação grava
se o preço era `PRELIMINARY` ou `FINAL` e se veio do fallback temporário da gestão.

## Invariantes
- Tipos: aporte `0`, resgate `1`, compra `2`, venda `3`.
- Somente a Glina aporta. Glina e clientes resgatam. Glina não compra nem vende.
- Compra reserva estoque da Glina; venda e resgate do cliente reservam posição; resgate da Glina
  reserva estoque. Aporte só altera saldo quando liquidado.
- Compra expira após `BUY_RESERVATION_DAYS` dias corridos; os demais tipos não expiram sozinhos.
- Financeiro é truncado em duas casas. Quantidade é truncada em oito casas. Exceção: o valor da
  posição (`market_value`) sai exato, com todas as casas (pedido do responsável em 08/12/2026).
- `OperationPricing`, `PolicyMovement` e `PositionMovement` são append-only.
- `PolicyBalance` e `PositionBalance` são projeções correntes mutáveis, sempre alteradas na mesma
  transação dos movimentos e sob `select_for_update` quando há disputa.
- Reprecificação cria versões, aplica apenas a diferença e recusa qualquer saldo histórico
  negativo.

## Slices
- `create_operation`: `POST /api/v1/operations`; confirma na gestão que o produto aceita operações (na hora, sem cache), precifica e cria a reserva idempotente.
- `change_operation_status`: `POST /api/v1/operations/{id}/status`; liquida ou cancela e, para aporte ou resgate liquidado, grava no outbox persistente a entrega ao Management. Não consulta o status do produto na gestão.
- `list_operations`: `GET /api/v1/operations`; período obrigatório por `trade_date`, filtros opcionais e histórico completo de precificações. `policy_id` é sempre o UUID da apólice no Management, nunca o UUID local.
- `expire_buy_reservations`: job que expira compras vencidas e libera estoque.
- `reprice_operation`: comando interno que versiona preço, quantidade e movimentos.
- `list_customer_positions`: `GET /api/v1/positions`; posição do cliente por período (uma linha por dia e apólice, com zero), com o preço do dia lido da gestão numa chamada por apólice (`DailyPriceReader.get_daily_prices`, nunca um dia por vez) e o valor exato (quantidade × preço, sem arredondar).
- `get_product_open_items`: `GET /api/v1/products/{product_code}/open-items`; operações aguardando liquidação, posições de clientes e estoque da Glina, sempre as três (usado pela gestão antes de suspender; ADR 0012). Só cópia local, nunca chama a gestão.
- `run_scenario_capital_movements`: comando `manage.py scenario_capital_movements --file <roteiro>
  --date <dia>`, **só para o teste local** gestão x mcore: cria e liquida os aportes e resgates da
  Glina do dia do roteiro (`local-test/scenario.json` da gestão) com o relógio parado nesse dia.
  A entrega à gestão segue pelo outbox, como em produção. Rodar de novo não duplica.
- `get_product_balance`: `GET /api/v1/products/{product_code}/balance`; saldo corrente emitido, da Glina, reservado e disponível para venda, sem alterar a projeção.

## domain
- `operation.py`: participantes, tipos, truncamento, cálculo da quantidade e efeitos nos saldos.
- `position.py`: posição no fim de cada dia (UTC) somando os movimentos, e valor exato da posição.
