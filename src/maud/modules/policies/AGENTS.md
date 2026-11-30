# policies: apólices do lado do passivo

Responsável por: uma linha por apólice, com o identificador dela no app de gestão
(`management_policy_id`), para o passivo apontar para a apólice (titulares; depois pedaços e reservas).
Não faz: cadastro da apólice (número, seguradora, vigência), que é do app de gestão; titulares (`holders`).

Não depende de nenhum módulo. `holders` depende dele (a relação titular × apólice aponta para `Policy`).

## Invariantes
- `id` é UUID gerado aqui. `management_policy_id` é único e nunca muda.
- O identificador vem pela API de leitura da gestão, nunca do banco dela (ADR 0008).
- Escrita só pelas slices; o admin é somente leitura.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
_(nenhuma ainda)_

## domain/
_(vazio)_
