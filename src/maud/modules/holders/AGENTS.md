# holders: titulares e a relação deles com as apólices

Responsável por: o titular, com identificador opaco e imutável e o link para o cliente
(`customers`); e a relação de cada titular com as apólices (início, término e status).
Não faz: a apólice em si (`policies`); pedaço, reserva e venda (módulos futuros); cadastro do
cliente, que é do sistema da Glina.

Depende de: `customers` (o titular aponta para `Customer`) e `policies` (a relação aponta para `Policy`).

## Invariantes
- `Holder.id` é UUID gerado aqui, nunca editado e sem significado de negócio (identificador opaco).
- Um titular por cliente (`OneToOne`). A referência da Glina mora no cliente, não aqui.
- Outros tipos de titular (a própria Glina, conta técnica) ainda não existem: decisão para depois.
- Relação: status `ACTIVE`, `SUSPENDED` ou `ENDED`. Término nunca antes do início; `ENDED` sempre
  com término; `ACTIVE` e `SUSPENDED` nunca com término.
- Uma relação não encerrada por titular e apólice. Depois de encerrada, pode abrir outra.
- As regras ficam em `domain/holder.py` e se repetem no banco (constraints em `models.py`).
- Escrita só pelas slices; o admin é somente leitura.

## Fachada (api.py)
_(vazia: preencher conforme outros módulos precisarem de algo daqui)_

## Slices
_(nenhuma ainda)_

## domain/
- `holder.py`: status da relação e `validate_holder_policy_period`.
