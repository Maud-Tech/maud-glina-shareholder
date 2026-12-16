# Diário do projeto

Uma entrada por entrega (uma slice, um ajuste, uma decisão pequena). **Mais nova em cima.** Quem escreve é quem entregou, normalmente pedindo à IA no fim da tarefa.
Decisão que vale para o projeto inteiro vira ADR em `docs/adr/`; aqui fica só o link.

Modelo:

```
## AAAA-MM-DD · <módulo> · <o que foi entregue, em poucas palavras>
- **O que mudou:** 1–2 linhas, em linguagem de negócio.
- **Por quê:** o motivo ou o pedido de origem.
- **Pendente / atenção:** o que ficou para depois, riscos, quem precisa olhar.
- **Autor:** nome (+ IA, se usou)
```

---

## 2026-12-16 · operations · aportes e resgates do roteiro de teste de processamento
- **O que mudou:** comando `scenario_capital_movements` cria e liquida, com o relógio parado no
  dia, os aportes e resgates da Glina de um dia do roteiro de teste da gestão
  (`local-test/scenario.json`). A entrega à gestão segue pelo outbox.
- **Por quê:** teste de processamento gestão x mcore: aportes e resgates nascem no passivo e
  precisam estar refletidos na gestão, num período passado (novembro de 2026).
- **Pendente / atenção:** só para teste local; relógio parado não existe em produção.
- **Autor:** Walter (+ IA)

## 2026-12-15 · operations · identidade pública da apólice unificada
- **O que mudou:** `/operations.policy_id` passou a devolver o UUID da apólice no Management,
  igual a `/products.policy_id`; o UUID local do Shareholder deixou de vazar no contrato.
- **Por quê:** eliminar dois identificadores diferentes com o mesmo nome e manter `product_code`
  como chave canônica entre os sistemas.
- **Pendente / atenção:** contrato público e teste de aceitação mudaram; avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-15 · integration · preço lido pelo recurso de produto
- **O que mudou:** o adapter do Management consulta a cota em
  `/products/{product_code}/price`, rota canônica que reúne produto e apólice.
- **Por quê:** remover a dependência do catálogo duplicado de `/policies`.
- **Pendente / atenção:** publicar o Management antes do Shareholder. Contrato do adapter mudou;
  avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-15 · shared · cache em Redis invalidado por geração
- **O que mudou:** Redis no compose (sem porta, com senha e ACL, sem disco) e `maud.shared.cache`: toda gravação no banco troca a geração depois do commit, então o cache nunca devolve dado de antes de uma gravação feita pelo app. Nada usa cache ainda; fica pronto para quando houver leitura que possa usar.
- **Por quê:** pedido de cache por app; regra do humano: usar quando possível, sem nunca arriscar dado errado em operação ([ADR 0013](adr/0013-redis-cache-with-generation.md)).
- **Pendente / atenção:**
  - Servidor: `REDIS_PASSWORD` no `.env` (`openssl rand -hex 32`) antes do `docker compose up`; sem ela o compose recusa subir.
  - SQL direto no banco: rodar `python manage.py clear_cache` depois (o compose já roda após o `migrate`).
  - Mexeu em `shared/` e nas instruções dos agentes: avisar o time.
- **Autor:** Walter (+ IA)

## 2026-12-15 · operations · posição pede os preços numa chamada por apólice
- **O que mudou:** a posição do cliente passa a pedir à gestão os preços do período inteiro de uma vez, uma chamada por apólice (`GET /policies/{code}/daily-prices`). Os valores devolvidos à Glina não mudam.
- **Por quê:** antes era uma chamada por dia e por apólice: um ano com 3 apólices dava ~1.100 chamadas, o porteiro desistia em 5 s (503 para a Glina) e os 3 workers do passivo podiam ficar presos, travando operações.
- **Pendente / atenção:**
  - Publicar a gestão antes do passivo (rota nova lá).
  - Porta nova `DailyPriceReader` em `operations/ports.py`; leitores que só sabem um dia (fakes de teste) caem no dia a dia. Os fakes `StaticPriceReader` e `AcceptancePriceReader` ganharam o período; nenhum teste existente foi alterado.
- **Autor:** Walter (+ IA)

## 2026-12-14 · integration · entrega imediata com confirmação de boleta
- **O que mudou:** após o commit da liquidação, o Shareholder tenta entregar o movimento imediatamente. Só marca `SENT` quando o Management responde `BOOKED`; `PENDING` conserva a causa e continua na fila sem consumir tentativas de transporte.
- **Por quê:** o worker deve ser retaguarda, e uma requisição apenas recebida pelo Management não pode ser confundida com boleta criada.
- **Pendente / atenção:** falhas de negócio são reavaliadas a cada cinco minutos; falhas de transporte usam backoff de até uma hora e não vão para fila morta. Shared, integration e operations mudaram, avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-14 · operations, integration · liquidações entregues ao Management
- **O que mudou:** aportes e resgates liquidados publicam um evento persistente e um worker o entrega de forma idempotente ao Management; falhas são reagendadas sem bloquear o webhook externo.
- **Por quê:** as boletas de capital devem nascer somente na liquidação e nenhum movimento pode ser perdido por indisponibilidade da gestão.
- **Pendente / atenção:** depende da nova rota do Management e de sua migration de `transactions`; publicar o Management antes do Shareholder. Contrato, jobs, outbox e operação mudaram; avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-11 · operations · o que está em aberto no produto
- **O que mudou:** `GET /api/v1/products/{product_code}/open-items` devolve, sempre juntas, as operações aguardando liquidação, as posições de clientes maiores que zero e o estoque da Glina. Usa só a cópia local da apólice.
- **Por quê:** a gestão não pode suspender, encerrar nem vencer uma apólice com algo em aberto; a Glina também precisa saber antes de pedir isso ([ADR 0012](adr/0012-management-reads-open-items.md)).
- **Pendente / atenção:**
  - Contrato, `AGENTS.md` raiz, ADR 0008 (nota) e `policies/api.py` (`find_policy_by_product_code`) mudaram; avisar o time.
  - A gestão chama a rota e o porteiro a repassa (subiram juntos, nos repositórios deles). Publicar o passivo antes do porteiro e da gestão.
  - Vencimento pela data continua sem essa checagem (registrado no ADR 0012).
- **Autor:** Walter (+ IA)

## 2026-12-11 · policies, operations · operação só em produto que aceita operações
- **O que mudou:** criar operação passou a perguntar à gestão, na hora e sem cache, se o produto aceita operações. Produto inativo, encerrado, com apólice vencida, sem regulamento ou sem conta ativa recusa com `422 policy_not_accepting_operations` (com os motivos da gestão); gestão sem resposta recusa com `422 policy_status_unavailable`; apólice divergente da cópia local recusa com `422 policy_out_of_sync`. O nome da cópia local é atualizado a cada operação criada. Liquidar e cancelar não consultam a gestão.
- **Por quê:** antes, o passivo criava operação em produto bloqueado na gestão: só conferia saldo, moeda e preço, e a cópia local da apólice nunca era atualizada.
- **Pendente / atenção:**
  - Códigos de erro novos no contrato com a Glina; o porteiro já repassa 422 sem alteração. Avisar o time e a Glina.
  - Testes existentes de operação passaram a usar uma gestão de mentira (fixture `management_accepts_operations` em `modules/operations/conftest.py` e `management_policy` em `tests/conftest.py`); nenhuma asserção mudou.
  - Próximo passo combinado: a gestão consulta o passivo antes de inativar ou encerrar o produto, ou de expirar a apólice, e recusa se houver operação aguardando liquidação, posição de cliente ou estoque da Glina.
  - **Pendência registrada (tratar no futuro):** apólice que vence sozinha pela data de fim não passa por essa checagem e pode vencer com posição ou operação em aberto.
- **Autor:** Walter (+ IA)

## 2026-12-10 · operations · saldo disponível do produto
- **O que mudou:** `GET /api/v1/products/{product_code}/balance` devolve o saldo corrente da apólice: total emitido, estoque da Glina, reservado e disponível para venda. Apólice sem movimentação retorna zeros sem criar registro.
- **Por quê:** permitir que o Gateway informe à Glina quanto estoque ainda pode ser vendido.
- **Pendente / atenção:** contrato, OpenAPI, `config/api.py` e instruções do módulo mudaram; avisar o time. Não há migration porque a consulta usa o `PolicyBalance` existente.
- **Autor:** Felipe (+ IA)

## 2026-12-10 · policies · apólice sincronizada pelo código do produto
- **O que mudou:** ao criar uma operação com um `product_code` ainda ausente localmente, o passivo consulta o produto na gestão e grava automaticamente a identidade técnica da apólice.
- **Por quê:** o contrato público pede o código do produto; a Glina não deve conhecer nem cadastrar o UUID interno da apólice no passivo.
- **Pendente / atenção:** depende do filtro `code` e dos dados de apólice em `GET /api/v1/products` do Management; publicar Management antes do passivo.
- **Autor:** Felipe (+ IA)

## 2026-12-09 · customers · lista de clientes
- **O que mudou:** `GET /api/v1/customers` devolve todos os clientes da Glina cadastrados no passivo, do mais antigo para o mais novo: `customer_id`, `external_reference` e `created_at`. A linha da própria Glina não sai.
- **Por quê:** pedido do Victor, para o Gateway repassar a lista de clientes à Glina.
- **Pendente / atenção:** sem paginação; se a base crescer muito, combinar `limit`/`offset`. Contrato (`openapi.json`) e acceptance novos: avisar o time.
- **Autor:** Victor (+ IA)

## 2026-12-08 · operations · posição do cliente por período
- **O que mudou:** `GET /api/v1/positions?customer_external_reference=&start_date=&end_date=` devolve a posição do cliente uma linha por dia e por apólice (com zero quando não tem nada), com quantidade total, reservada e disponível no fim do dia (UTC), id da posição, preço do dia lido da gestão e `market_value` = quantidade × preço, exato.
- **Por quê:** a Glina precisa consultar a posição do cliente dela num dia ou num período. A quantidade de cada dia sai da soma dos movimentos (já com as reprecificações), porque o saldo corrente só guarda o hoje.
- **Pendente / atenção:** o valor sai sem arredondar, com todas as casas (pedido do Walter), diferente do financeiro das operações (duas casas). Um preço por dia e apólice é pedido à gestão: período longo com muitas apólices faz muitas chamadas. Gestão sem preço ou fora do ar → `503 price_unavailable`. Mudou `config/api.py`: avisar o time.
- **Autor:** Walter (+ IA)

## 2026-12-07 · operations · consulta completa por período
- **O que mudou:** `GET /api/v1/operations` exige período inclusivo por `trade_date`, aceita filtros opcionais por cliente, apólice e status e devolve todos os dados da operação com o histórico de precificações.
- **Por quê:** fundir listagem e detalhe numa única rota para a Glina consultar operações e reprocessamentos.
- **Pendente / atenção:** o Gateway ainda precisa encaminhar a consulta. Contrato, acceptance e instruções mudaram: avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-04 · operations, integration · preço consultado no Management
- **O que mudou:** a criação de operações consulta a API interna de preço e grava em `OperationPricing` se a versão era provisória/definitiva e se veio do fallback temporário.
- **Por quê:** integrar os dois apps agora, mantendo o valor `10` explícito até o cálculo real ficar pronto.
- **Pendente / atenção:** remover o fallback no Management quando o cálculo entrar. O humano deve gerar/aplicar a migration de `operations`. Model, API, acceptance, contrato e instruções mudaram: avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-04 · operations, policies · ciclo completo de operações e saldos versionados
- **O que mudou:** apólices ganharam código compartilhado de 12 dígitos e nome. As rotas de criar, liquidar e cancelar operações agora tratam aporte, resgate, compra e venda com reservas, saldos correntes, movimentos append-only, expiração da compra e reprecificação auditável. O preço temporário é `10` por adapter configurável.
- **Por quê:** controlar estoque intraday e posição do cliente sem perder o histórico quando o preço altera a quantidade ([ADR 0011](adr/0011-versioned-operation-pricing.md)).
- **Pendente / atenção:** o humano deve gerar e aplicar as migrations de `policies` e `operations`; a gestão ainda precisa expor a rota real de preço. Models, fachadas, API, acceptance, contrato e instruções mudaram: avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-03 · customers · cadastro real de cliente e Glina padrão
- **O que mudou:** `POST /api/v1/customers` agora grava um cliente com UUID interno e a referência textual recebida da Glina, protegido por chave de API e `Idempotency-Key`. Repetir a mesma chave devolve o mesmo cliente; referência já cadastrada com outra chave volta `409` com o UUID existente. A única linha `GLINA`, dona das apólices, é criada automaticamente após preparar o banco, sem rota pública.
- **Por quê:** primeiro fluxo real do Gateway para o Shareholder; a Glina precisa cadastrar o cliente sem enviar dados pessoais.
- **Pendente / atenção:** o Gateway ainda usa mock e precisa passar a encaminhar esta chamada. O formato textual da referência externa foi mantido por decisão de 03/12. `config/api.py`, contrato HTTP e inicialização do módulo mudaram: avisar o time.
- **Autor:** Felipe (+ IA)

## 2026-12-02 · policies, operations · preço da apólice vem da gestão
- **O que mudou:** a tabela de preço (`PolicyPrice`) saiu do passivo. A boleta troca o `price` (FK) por `price_date` e guarda o `unit_price`; a posição já guardava `current_price` e `price_reference_date`. Os dois pegam o preço no app de gestão.
- **Por quê:** decisão do Walter: a tabela de preço fica na gestão.
- **Pendente / atenção:** gerar e aplicar as migrations (`policies` e `operations` mudaram). A gestão ainda não tem tabela de preço de apólice nem rota de leitura dela; o adapter do passivo entra quando ela existir. A pendência do `@append_only` saiu junto com a tabela.
- **Autor:** Walter (+ IA)

## 2026-12-02 · customers, policies, operations · modelo de banco do passivo (boletas e posição diária); holders saiu
- **O que mudou:** o módulo `holders` saiu: boleta e posição apontam direto para o cliente. `Customer` ganhou `customer_type` (`CLIENT` ou `GLINA`): a Glina é uma linha (só uma, sem referência externa) e é a dona das apólices. `Policy` ganhou `total_pieces` e `synced_at`; `PolicyPrice` novo (preço por data e versão, nunca editado). Módulo novo `operations`: `Operation` (boleta: tipo 0–3 do contrato, cliente, apólice, preço usado, quantidade, valor, moeda, boleta ligada, cautela da venda, status, datas) e `Position` (foto diária por cautela, no modelo do mcore).
- **Por quê:** decisões do Walter de 01/12 e 02/12 (modelo igual ao mcore; a Glina é dona; tirar o titular e ligar direto ao cliente).
- **Pendente / atenção:** **gerar e aplicar as migrations de novo** (`holders` saiu, `customers` e `policies` mudaram, `operations` é novo). O banco local tem as tabelas `holders_*`: mais simples recriar o banco. `PolicyPrice` ficou sem `@append_only`: com a marca, os testes com `transaction=True` falham porque a limpeza do banco de teste usa TRUNCATE e o trigger recusa (vale para qualquer ledger; arrumar no `shared`, avisando o time). Em aberto: boleta com data para trás; jeitos de escolher a cautela além de FIFO; formato do preço e da quantidade que a gestão manda. Nenhuma slice ainda.
- **Autor:** Walter (+ IA)

## 2026-11-30 · customers, holders · cliente com só a referência da Glina; created_at e updated_at em toda tabela
- **O que mudou:** módulo `customers` (`Customer`: só `external_reference`, obrigatória e única; nenhum dado pessoal). `Holder` perdeu tipo e referência externa: agora tem só o link para o cliente (um titular por cliente). Toda tabela de `maud.*` ganhou `created_at` e `updated_at`, com teste de arquitetura; outbox e idempotência gravam o `updated_at` junto.
- **Por quê:** decisões do Walter: da Glina só o id do cliente; o titular aponta para o cliente; os outros tipos de titular (a Glina, conta técnica) ficam para depois.
- **Pendente / atenção:** **gerar e aplicar as migrations de novo** (`customers` nova; `holders`, `policies`, `shared` e `example` mudaram). Se o titular antigo tiver linhas no banco local, o `makemigrations` pede valor para o `customer`: mais simples apagar as migrations locais e recriar o banco.
- **Autor:** Walter (+ IA)

## 2026-11-30 · shared · usuário do admin com chave UUID
- **O que mudou:** `shared.User` (igual ao do Django, com `id` UUID) e `AUTH_USER_MODEL = "shared.User"`. O teste de UUID passou a cobrir o usuário; ficam de fora só as tabelas internas do Django (grupo, permissão, log do admin) e as de ligação que ele cria.
- **Por quê:** ADR 0010, id sequencial nunca; trocado antes de o passivo ir para produção (depois exigiria banco novo).
- **Pendente / atenção:** **banco de desenvolvimento do passivo precisa ser recriado**: apagar as migrations locais, apagar o banco, gerar e aplicar de novo, e criar o superusuário de novo.
- **Autor:** Walter (+ IA)

## 2026-11-30 · projeto · chave UUID sempre, toda rota protegida e Swagger com login
- **O que mudou:** regra escrita no [ADR 0010](adr/0010-uuid-keys-and-protected-routes.md) e no AGENTS: toda tabela com chave primária UUID (nunca sequencial); toda rota da API exige chave; Swagger em `/api/v1/docs` e schema em `/api/v1/openapi.json` só com login de staff do admin. Testes de arquitetura travam as três coisas. `docs/contracts/openapi.json` regerado.
- **Por quê:** pedido do Walter: nada de id sequencial no passivo, Swagger desde já e autenticação protegendo todas as rotas.
- **Pendente / atenção:** as tabelas internas do Django (usuário, grupo, permissão, log do admin) continuam com id inteiro. Para ver o Swagger, entrar antes no `/admin/` com usuário staff.
- **Autor:** Walter (+ IA)

## 2026-11-30 · policies, holders · tabelas dos participantes do passivo
- **O que mudou:** módulos `policies` (apólice no passivo, ligada à apólice da gestão pelo `management_policy_id`) e `holders` (titular com UUID opaco e imutável, tipo Glina/cliente/conta técnica e referência externa da Glina, obrigatória e única; relação titular × apólice com início, término e status ativo/suspenso/encerrado). As regras ficam no `domain/` e se repetem como constraints no banco. Admin só leitura.
- **Por quê:** tarefa "Controle de passivo": criação do app e das tabelas dos participantes do passivo.
- **Pendente / atenção:** **gerar e aplicar as migrations** de `policies` e `holders` (`makemigrations policies holders` + `migrate`). Ainda sem slices: cadastrar titular (quando alguém se cadastra na Glina), registrar a apólice lida da gestão, vincular, suspender e encerrar. Tamanho máximo da referência externa (255) escolhido sem combinar com a Glina.
- **Autor:** Walter (+ IA)

## 2026-11-30 · projeto · app de passivo passa a se chamar maud-glina-shareholder
- **O que mudou:** o repositório, o pacote (`pyproject.toml`) e o banco passam de `liability` para `shareholder` (`maud-glina-shareholder`, `maud_glina_shareholder`). O ADR 0008 virou `0008-shareholder-app.md`. Porteiro e gestão atualizaram a referência. Em português continua "app de passivo".
- **Por quê:** pedido do Walter: o nome do app é Shareholder.
- **Pendente / atenção:** renomear o repositório no GitHub e a pasta local; quem já tem `.env` troca `POSTGRES_DB` para `maud_glina_shareholder` (banco de dev novo, vazio).
- **Autor:** Walter (+ IA)

## 2026-11-26 · projeto · whitenoise serve os arquivos estáticos
- **O que mudou:** o `whitenoise` (middleware logo depois do `SecurityMiddleware`) serve o `staticfiles/` que o `collectstatic` gera no build, comprimido. O admin abre com CSS em produção, sem nginx.
- **Por quê:** o gunicorn não serve arquivo estático.
- **Pendente / atenção:** armazenamento `CompressedStaticFilesStorage`, sem manifesto (o com manifesto quebra página que usa `{% static %}` quando o `collectstatic` não rodou, como nos testes).
- **Autor:** Walter (+ IA)

## 2026-11-26 · projeto · build leva as migrations e roda migrate e collectstatic
- **O que mudou:** a imagem leva as migrations da pasta do projeto (fora do git) e o build falha se algum model mudou sem migration gerada. O `collectstatic` roda no build. Novo serviço `migrate` no `docker-compose.yml`, que aplica as migrations antes da API e do Worker. Novo `.dockerignore`: `.env`, `.git` e `.venv` não entram mais na imagem.
- **Por quê:** cada ambiente tem o próprio banco e as próprias migrations; a imagem precisa levar exatamente as da pasta de quem faz o build, para o histórico do banco não se perder quando um model muda.
- **Pendente / atenção:** no servidor, o build é sempre na mesma pasta (clone novo não tem as migrations já aplicadas no banco de lá). O admin em produção precisa de quem sirva o `staticfiles/` (gunicorn não serve). Build não testado na máquina de quem entregou (sem Docker).
- **Autor:** Walter (+ IA)

## 2026-11-26 · projeto · migrations fora do git
- **O que mudou:** migration não vai mais para o git. O `.gitignore` ignora os arquivos de `migrations/` (menos o `__init__.py`); o hook `pre-commit`, o `scripts/check.py` e o CI recusam migration; as que estavam no repositório saíram do git. Os testes montam as tabelas direto dos models. A proteção dos ledgers saiu da migration 0002 e passou para o `post_migrate`, com `@append_only` no model. O hook `pre-push` ganhou permissão de execução (sem ela o git o ignorava).
- **Por quê:** combinado do time: migration nunca sobe, e o agente nunca roda `makemigrations` nem `migrate` ([ADR 0009](adr/0009-migrations-out-of-git.md)).
- **Pendente / atenção:** no próximo `git pull`, as migrations que estavam no git somem da sua pasta; o banco local não muda. Para os hooks rodarem: `git config core.hooksPath .githooks`, uma vez por clone. `pytest` não rodou na máquina de quem entregou (sem Postgres); conferir no CI.
- **Autor:** Walter (+ IA)

## 2026-11-26 · projeto · app de passivo da arquitetura Glina
- **O que mudou:** repositório criado a partir do `maud-boilerplate` como o "App de passivo" do desenho da arquitetura Glina. Nome, banco (`maud_glina_liability`) e portas próprias (API 8001, Postgres 5434); `docs/context.md`, glossário e README escritos a partir do desenho. Nenhum módulo de negócio ainda.
- **Por quê:** a arquitetura fechada com o time tem três repositórios (porteiro, app de passivo, app de gestão), com passivo e gestão separados desde o começo ([ADR 0008](adr/0008-shareholder-app.md)).
- **Pendente / atenção:** escolher os nomes em inglês dos termos do glossário; criar o primeiro módulo (skill `new-module`) e depois remover o `example`.
- **Autor:** Walter (+ IA)

## 2026-11-25 · projeto · nomes em inglês e integration sem banco
- **O que mudou:** todo nome passou a ser em inglês: nomes de teste, arquivos de `docs/` (`journal.md`, `architecture.md`, `glossary.md`, `contracts/`, ADRs) e skills (`new-feature`, `new-migration`, `new-module`). Comentários, docs e mensagens continuam em português. A `integration` deixou de ser app Django (sem migrations, models, domain e api vazios).
- **Por quê:** misturar idiomas nos nomes confunde busca, revisão e agentes de IA ([ADR 0003](adr/0003-language.md)). A `integration` só fala com parceiros, não guarda dados.
- **Pendente / atenção:** o `check.py` agora recusa nome com acento (ruff `PLC2401`) e nome com palavras comuns em português (`tests/architecture/test_english_names.py`). Palavra fora da lista passa: revise nomes novos.
- **Autor:** boilerplate (+ IA)

## 2026-11-24 · projeto · criado a partir do maud-boilerplate
- **O que mudou:** estrutura base (monolito modular, `shared/`, `integration/`, `jobs/`, módulo de demonstração `example`), checagens, instruções e skills dos agentes de IA.
- **Por quê:** começar no padrão da Maud, sem reinventar a arquitetura.
- **Pendente / atenção:** seguir o "Primeiros passos" do `README.md` (nome do projeto, `docs/context.md`, glossário, primeiro módulo real e remoção do `example`).
- **Autor:** boilerplate
