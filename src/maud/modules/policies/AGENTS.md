# policies: apólices do lado do passivo e o preço delas

Responsável por: uma linha por apólice, com o identificador dela no app de gestão
(`management_policy_id`) e a quantidade total (`total_pieces`); e o preço do pedaço por data
(`PolicyPrice`), como a gestão divulga. O worker do passivo lê a API da gestão e grava aqui.
Não faz: cadastro da apólice (número, seguradora, vigência) nem o cálculo do preço, que são do
app de gestão; boletas e posição (`operations`).

Não depende de nenhum módulo. `operations` depende dele (boleta e posição apontam para a apólice
e para o preço usado).

## Invariantes
- `id` é UUID gerado aqui. `management_policy_id` é único e nunca muda.
- Tudo vem pela API de leitura da gestão, nunca do banco dela (ADR 0008).
- `total_pieces` > 0. A soma das cautelas da apólice no dia tem de bater com ele.
- `PolicyPrice` nunca é editado: correção chega como versão nova da mesma data. Ainda sem
  `@append_only` (o TRUNCATE do teste transacional é recusado; ver journal de 2026-12-02).
  Uma linha por apólice, data e versão. O preço divulgado pela gestão é o preço usado.
- Escrita só pelas slices; o admin é somente leitura.

## Em aberto
- Formato do preço e da quantidade que a gestão manda.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
_(nenhuma ainda)_

## domain/
_(vazio)_
