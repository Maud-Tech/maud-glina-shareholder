# customers: clientes que vêm da Glina

Responsável por: o cliente que se cadastrou na Glina. Da Glina a Maud guarda só o id dele lá
(`external_reference`); nenhum dado pessoal.
Não faz: titular e relação com apólices (`holders`); cadastro do cliente, que é do sistema da Glina.

Não depende de nenhum módulo. `holders` depende dele (o titular aponta para o cliente).

## Invariantes
- `id` é UUID gerado aqui (é o `customer_id` que volta para a Glina). `external_reference` é obrigatória e única.
- Nenhum dado pessoal: só a referência externa.
- Escrita só pelas slices; o admin é somente leitura.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
_(nenhuma ainda; a primeira será a de `POST /api/v1/customers`)_

## domain/
- `customer.py`: `validate_external_reference`.
