# 0012: A gestão consulta o passivo antes de suspender, encerrar ou vencer a apólice

Status: aceito (11/12/2026)

## Contexto
O ADR 0008 dizia que só o passivo chama a gestão e que a gestão não sabe que o passivo existe.
Mas quem sabe se ainda há clientes, estoque da Glina ou operação aguardando liquidação num produto
é o passivo. Sem perguntar a ele, a gestão podia inativar ou encerrar um produto (ou expirar a
apólice) com tudo isso em aberto, e as operações pendentes ficariam sem como terminar direito.

## Decisão
- O passivo expõe `GET /api/v1/products/{product_code}/open-items`: operações aguardando
  liquidação (`RESERVED`), posições de clientes maiores que zero e estoque da Glina, sempre as três.
- A gestão chama essa rota, **só para ler**, antes de inativar ou encerrar o produto e antes de
  expirar a apólice. Havendo qualquer coisa em aberto, recusa com `409 product_has_open_items`,
  citando tudo o que está em aberto de uma vez. Passivo sem resposta: recusa também
  (`422 open_items_unavailable`); nunca suspende sem saber.
- A Glina acessa a mesma rota pelo porteiro, para saber antes se pode pedir a suspensão.
- A rota usa só a cópia local da apólice; não chama a gestão de volta (sem chamada circular).
- Continua valendo: nenhum app lê o banco do outro; a chamada é pela API, com `X-Api-Key`.

## Consequências
- Fica impossível suspender, encerrar ou expirar pela gestão com posição, estoque ou operação
  pendente; a recusa diz exatamente o quê.
- A gestão passa a depender do passivo para essas três ações (não para as demais) e ganha
  `SHAREHOLDER_API_URL` e `SHAREHOLDER_API_KEY` no `.env`.
- **Fica em aberto (tratar no futuro):** a apólice que vence sozinha pela data de fim não passa
  por essa checagem e pode vencer com coisas em aberto.
- Descartado: a gestão ler o banco do passivo (quebra o ADR 0008) e o passivo avisar a gestão por
  evento a cada mudança (mais peças para uma pergunta que só importa na hora de suspender).
