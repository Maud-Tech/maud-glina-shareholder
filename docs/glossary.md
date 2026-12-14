# Glossário

Fonte única dos termos. **Todo nome no código é em inglês** (arquivos, classes, funções, variáveis, testes, campos, eventos); **comentários, docs e mensagens podem ser em português** ([ADR 0003](adr/0003-language.md)). A coluna "Código" é o nome que se usa no código. Termo novo entra aqui antes de entrar no código.

## Termos do negócio

Termo com "_a definir_" na coluna "Código" ainda não tem nome em inglês: escolha com o time e preencha antes de usar no código.

| Português (negócio) | Código | Definição |
|---|---|---|
| App de passivo | este app (`maud-glina-shareholder`) | Sabe de quem é cada pedaço. É com ele que a Glina fala. |
| App de gestão | `maud-glina-management` | Sabe o que existe e quanto vale. Este app só lê dele. |
| Porteiro | `maud-glina-api` | A única porta pública da Maud. Repassa as chamadas da Glina para este app. |
| Cliente | `Customer` | Quem se cadastrou na Glina. A Maud guarda só o id dele lá (`external_reference`), nenhum dado pessoal. O `id` é o `customer_id` que volta para a Glina. A própria Glina também é uma linha, de tipo `GLINA`. |
| Tipo do cliente | `customer_type` (`CLIENT`, `GLINA`) | Cliente da Glina ou a própria Glina (uma só, sem referência externa). Identifica a Glina. |
| Referência externa | `external_reference` | O id que a Glina usa para o cliente. Sempre existe no cliente e não se repete; vazia na linha da Glina. |
| Apólice | `Policy` | Identidade sincronizada do app de gestão, localizada pelo código compartilhado do produto. |
| Identificador da apólice na gestão | `management_policy_id` | UUID da apólice no app de gestão, lido pela API de leitura dela. |
| Aceita operações | `accepts_operations` | Se o produto pode receber operação nova agora, segundo a gestão. Conferido na gestão a cada operação criada, nunca em cópia local nem em cache. |
| Motivo do bloqueio | `operation_blockers` | Códigos da gestão que explicam por que o produto não aceita operações (ex.: `product_not_active`, `policy_expired`). |
| Código do produto | `product_code` | Código numérico compartilhado entre gestão e passivo: `YYYYMM` + sequência mensal de seis dígitos. |
| Preço da operação | `OperationPricing` | Versão imutável do preço, data de referência, quantidade calculada e resíduo. |
| Boleta | `Operation` | Uma por operação: aporte, resgate, compra ou venda. O `id` é o `operation_id` que volta para a Glina. |
| Tipo da boleta | `operation_type` (`CONTRIBUTION` 0, `REDEMPTION` 1, `BUY` 2, `SELL` 3) | Os números são os do contrato com a Glina. |
| Status da boleta | `OperationStatus` (`RESERVED`, `CANCELED`, `SETTLED`, `EXPIRED`) | Reservada no clique do cliente; depois cancelada, liquidada ou expirada. |
| Saldo da apólice | `PolicyBalance` | Projeção corrente das quantidades emitida, pertencente à Glina, reservada e disponível. |
| Movimento da apólice | `PolicyMovement` | Revisão append-only dos deltas que explicam o saldo da apólice. |
| Posição | `PositionBalance` | Projeção corrente da quantidade total, reservada e disponível de um cliente numa apólice. |
| Movimento da posição | `PositionMovement` | Revisão append-only dos deltas que explicam a posição do cliente. |
| Data da posição | `position_date` | O dia da posição consultada; a posição é a do fim do dia (UTC), somando os movimentos até a meia-noite. |
| Valor da posição | `market_value` | Quantidade × preço do dia (lido da gestão), exato, com todas as casas decimais. |
| Pedaço | _a definir_ | Tem um dono e um estado. A soma dos pedaços tem de ser igual ao total conferido. |
| Reserva | _a definir_ | Pedaços separados para um cliente antes da confirmação. Expira. |
| Negócio | _a definir_ | _a definir com o time_ |
| Ajuste | _a definir_ | Aberto quando chega retificação de um fechamento já usado. Visível ao cliente. |
| Total conferido | _a definir_ | Total que a gestão conferiu com a custódia. Teto de vendidos + reservados. |
| Fechamento | _a definir_ | Publicado pela gestão por apólice, data e versão. Este app guarda uma cópia do que leu. |
| Versão usada / vigente | _a definir_ | Versão do fechamento que o negócio usou / que vale hoje. |
| Preço do dia | _a definir_ | _a definir com o time_ |
| Item de conferência | _a definir_ | Aberto quando a conferência diária não bate. Nada se corrige sozinho. |
| Item | `Item` | Registro do módulo de demonstração `example`. Apague quando o módulo sair. |

## Termos da arquitetura (vêm do boilerplate)

| Português | Código | Definição |
|---|---|---|
| Módulo | `src/maud/modules/<módulo>/` | Contexto de negócio. Só importa módulos abaixo dele, e só pelo `api.py`. |
| Fachada | `api.py` | Única parte de um módulo que outros módulos podem importar. Mudar é mudar contrato. |
| Slice / caso de uso | `features/<verbo_substantivo>/` | Um comando ou uma consulta, com handler, schemas, endpoint e teste juntos. |
| Comando / consulta | `<Acao>Command` / `<Acao>Query` | Entrada de uma slice que muda dados / que só lê. |
| Domínio | `domain/` | Regras puras do módulo: sem Django, sem banco, sem relógio. |
| Data-base | `base_date` | Dia a que um número se refere (não confundir com quando foi calculado). |
| Dinheiro | `Money` | Valor + moeda, em Decimal. Moedas diferentes não operam; arredondar é explícito. |
| Cota | `Shares` | Quantidade de cotas, em Decimal com até 8 casas. Excesso de casas é recusado. |
| Outbox | `OutboxEvent` | Fila de eventos para fora, gravada na mesma transação do fato; o Worker entrega. |
| Chave de idempotência | `Idempotency-Key` | Identificador do pedido; repetir não duplica o efeito. |
| Ledger | `append_only(...)` | Tabela de lançamentos só com INSERT. Correção é estorno, nunca UPDATE/DELETE. |
| Estorno | `reversal` | Lançamento que anula outro, referenciando-o. O original nunca é apagado. |
