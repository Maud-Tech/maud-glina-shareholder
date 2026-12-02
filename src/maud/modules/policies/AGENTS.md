# policies: apólices do lado do passivo

Responsável por: uma linha por apólice, com o identificador dela no app de gestão
(`management_policy_id`) e a quantidade total (`total_pieces`). O worker do passivo lê a API da
gestão e grava aqui.
Não faz: cadastro da apólice (número, seguradora, vigência) nem o preço, que são do app de gestão
(boleta e posição pegam o preço lá); boletas e posição (`operations`).

Não depende de nenhum módulo. `operations` depende dele (boleta e posição apontam para a apólice).

## Invariantes
- `id` é UUID gerado aqui. `management_policy_id` é único e nunca muda.
- Tudo vem pela API de leitura da gestão, nunca do banco dela (ADR 0008).
- `total_pieces` > 0. A soma das cautelas da apólice no dia tem de bater com ele.
- Sem tabela de preço: o preço mora na gestão.
- Escrita só pelas slices; o admin é somente leitura.

## Em aberto
- Formato da quantidade e do preço que a gestão manda.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
_(nenhuma ainda)_

## domain/
_(vazio)_
