# customers: clientes da Glina e a própria Glina

Responsável por: o cliente que se cadastrou na Glina (da Glina a Maud guarda só o id dele lá,
`external_reference`; nenhum dado pessoal) e a linha da própria Glina, dona das apólices.
Não faz: boletas e posição (`operations`); cadastro do cliente, que é do sistema da Glina.

Não depende de nenhum módulo. `operations` depende dele (boleta e posição apontam para o cliente).

## Invariantes
- `id` é UUID gerado aqui (é o `customer_id` que volta para a Glina).
- `customer_type` identifica a Glina: `GLINA` na linha dela (uma só), `CLIENT` nos clientes.
- Cliente sempre com `external_reference` (única); a Glina sempre sem.
- Nenhum dado pessoal: só a referência externa.
- Escrita só pelas slices; o admin é somente leitura.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
- `register_customer`: `POST /api/v1/customers`; cria `CLIENT` pela referência externa e devolve
  o UUID interno. A mesma `Idempotency-Key` devolve a mesma resposta; referência existente com
  outra chave volta `409` com o `customer_id` já cadastrado.

## domain/
- `customer.py`: `CustomerType` e `validate_external_reference`.
