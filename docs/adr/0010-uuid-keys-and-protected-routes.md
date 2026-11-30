# 0010: Chave primária sempre UUID, toda rota protegida e Swagger desde o começo

Status: aceito (30/11/2026)

## Contexto
O passivo guarda de quem é cada pedaço e é o app com que a Glina fala. Id sequencial expõe volume
e ordem de cadastro e permite adivinhar registros vizinhos. Rota sem autenticação, mesmo
esquecida, é uma porta aberta. E o contrato da API precisa estar visível para o time desde a
primeira rota, não no fim.

## Decisão
- **Toda tabela do projeto tem chave primária UUID** (`UUIDField(primary_key=True, default=uuid.uuid4, editable=False)`). Id sequencial nunca. Vale para os models de `maud.*`, inclusive o usuário do admin (`shared.User`, `AUTH_USER_MODEL`). As tabelas internas do Django (grupo, permissão, log do admin) e as de ligação que ele cria seguem as do Django.
- **Toda tabela do projeto tem `created_at` (`auto_now_add`) e `updated_at` (`auto_now`).** Com `save(update_fields=...)`, o `updated_at` entra na lista.
- **Toda rota da API exige autenticação** (`auth=ApiKey()` no `NinjaAPI`). Nenhuma rota com `auth=None`.
- **Swagger desde já:** `/api/v1/docs` (tela) e `/api/v1/openapi.json` (schema), só com login de staff do admin. Para testar rota pela tela, o botão "Authorize" recebe a chave.
- Fora da API e do admin, rota pública só com motivo escrito em `PUBLIC_PATHS` (hoje só `health`).

## Consequências
- Testes de arquitetura travam as regras: `tests/architecture/test_uuid_primary_keys.py`, `tests/architecture/test_timestamps.py` e `tests/architecture/test_security.py` (operação sem segurança, rota pública fora da lista, Swagger sem login, chamada sem chave que não volta 401).
- Model novo sem `id` UUID quebra o `check.py`, mesmo com o `DEFAULT_AUTO_FIELD` do Django.
- Swagger aberto ao público: descartado, mostraria o contrato inteiro para quem passasse.
