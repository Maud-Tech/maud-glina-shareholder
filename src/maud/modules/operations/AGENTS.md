# operations: boletas e posição diária por cautela

Responsável por: a boleta (uma por operação: aporte, resgate, compra ou venda) e a posição
diária por cautela, no modelo do mcore (`TransactionTicket` e `closed_position`).
Não faz: o cliente (`customers`); a apólice, a quantidade e o preço dela (`policies`); IR, IOF,
evento ou fator (o passivo só recebe o preço da apólice).

Depende de: `customers` (boleta e posição apontam para `Customer`) e `policies` (apontam para
`Policy`). O preço vem do app de gestão (API de leitura, por adapter em `integration/`).

## Invariantes
- `Operation.id` é o `operation_id` que volta para a Glina. Tipo com os números do contrato:
  0 aporte, 1 resgate, 2 compra, 3 venda. Status `RESERVED`, `CANCELED`, `SETTLED`, `EXPIRED`.
- A Glina é dona das apólices (cliente de tipo `GLINA`): a compra de um cliente é uma venda da
  Glina mais uma compra do cliente, ligadas por `related_operation`.
- Venda: `lot_method` diz como escolher a cautela (FIFO é um dos jeitos). `CHOSEN` ⇔ a venda
  aponta a cautela em `opening_operation` (a boleta que abriu a cautela). Sem tabela venda × cautela.
- Preço da boleta: pego na gestão; grava o valor (`unit_price`) e a data dele (`price_date`). Data,
  preço e quantidade andam juntos: vazios só enquanto a gestão não tem preço para a apólice.
- Preço da posição: pego na gestão (`current_price` + `price_reference_date`).
- Posição: uma linha por cautela por dia (`position_date` + `opening_operation`), quantidade > 0.
  Fechamento = foto anterior + boletas liquidadas no dia.
- Validar operação = última foto + boletas de hoje. O clique do cliente já cria a boleta
  reservada (trava na linha da apólice: cliques ao mesmo tempo passam um por vez).
- As regras ficam no banco (constraints em `models.py`); os tipos em `domain/operation.py`.
- Escrita só pelas slices; o admin é somente leitura.

## Em aberto
- Boleta com data para trás (o ideal é nem permitir).
- Quais jeitos de escolher a cautela além de FIFO, e qual a Glina usa.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
_(nenhuma ainda)_

## domain/
- `operation.py`: `OperationType`, `OperationStatus`, `LotMethod`.
