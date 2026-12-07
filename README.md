# Oliveira Games e Telefonia 🎮📱

Loja de games e assistência técnica em Brusque/SC — site novo, moderno, pronto
para o domínio **oliveiragames.com.br**.

Loja em Brusque/SC desde 2012. Venda de consoles, jogos, PCs gamer e celulares
novos e seminovos, com assistência técnica própria (celular, console e
computador) e orçamento imediato.

- **Endereço:** Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC — CEP 88350-010 (próximo à Lemus Calçados)
- **WhatsApp:** (47) 99179-4545 · **E-mail:** oliveirabqx1717@gmail.com
- **Instagram:** [@oliveirabqx](https://www.instagram.com/oliveirabqx/)
- **Horário:** seg–sex 08–18h · sáb 08–15h · dom e feriados fechado

## O que o sistema faz (v4)

| Área | Recurso |
|---|---|
| **Landing page pública** | Logo oficial sem fundo (`frontend/public/logo.png`), hero, catálogo por categoria/subcategoria, busca, selo de estoque, garantia; **tema claro e escuro** com alternância no topo (segue a preferência do sistema; salva a escolha) |
| **Taxonomia** | Games > Jogos, Acessórios, Controles, Consoles · Celulares > Novos, Seminovos, Carregadores · PC Gamer > Computadores, Acessórios · Áudio > Caixas de som, Fones, Outros — gerenciável no admin |
| **Acompanhar OS** | Página `/acompanhar` com linha do tempo do reparo, sem expor telefone; botão no topo e link no rodapé. **O cliente NÃO abre OS**: o site público só consulta (o cartão “Acompanhe seu reparo” da landing foi removido a pedido da loja) |
| **Assistência (pública)** | Seção com exatamente 2 ações: **Solicitar orçamento** (WhatsApp com mensagem pronta, ou o formulário de pedido de orçamento — que NÃO abre OS) e **Consultar OS** (protocolo + status) |
| **Consulta de IMEI (admin/agente)** | No cadastro do aparelho, informe só o IMEI: o sistema preenche marca/modelo pela base TAC offline (Osmocom + MoazEb). Se o TAC não existir, erro claro e preenchimento manual — ver `docs/imei.md` |
| **Venda online** | Comprar com **Mercado Pago** (checkout) ou **reservar pelo WhatsApp** (gera link `wa.me`) |
| **Vendas (admin)** | Venda no balcão (produtos, quantidade, total automático, pagamento dinheiro/pix/cartão/MP) + pedidos online na mesma lista, com confirmação/cancelamento |
| **Assistência (admin) — v4 completa** | OS para **celular, console e computador**: IMEI (só celular, com lookup offline) ou nº de série; **checklist de entrada** (tela, traseira, botões, bateria, acessórios, observações); técnico responsável; **serviços da tabela de preços** + serviço avulso; **peças do estoque** (baixa ao entregar); mão de obra, desconto e **total calculado**; garantia em dias; status recebido → em análise → aguardando aprovação → aprovado → em reparo → pronto → entregue (ou cancelado); histórico completo; “pronto” dispara o aviso no WhatsApp; **impressão térmica 80mm** da OS (2 vias) — ver `docs/impressora-termica.md` |
| **Tabela de serviços fixos (v4)** | Catálogo de serviços por tipo de aparelho (celular, console, computador, outros) com preço — criar/editar/desativar no admin. Seed com 14 serviços (ex.: troca de bateria, troca de tela, limpeza + pasta térmica, formatação + backup) |
| **Clientes (v4)** | Cadastro com **CPF opcional e validado** (11 dígitos + verificadores; aceita com/sem máscara), exibido na OS impressa e no detalhe do cliente — **nunca** na consulta pública de OS |
| **Caixa / financeiro (v4)** | OS entregue **e paga** e vendas pagas geram receita no caixa automaticamente (sem duplicar). Tela Caixa: saldo do dia, entradas/saídas, lançamento manual, **fechamento do dia** por método de pagamento e relatório (OS pagas no período, ticket médio) |
| **Impressora térmica (v4)** | Configuração no admin (nome, largura 80mm, impressão automática ao criar OS, nº de vias, QZ Tray host/porta). Impressão via navegador (layout 80mm); impressão direta ESC/POS exige o QZ Tray no PC da loja — ver `docs/impressora-termica.md` |
| **Instalação automática na VPS (v5)** | `install-vps.sh`: pergunta o domínio, gera as credenciais, sobe com HTTPS automático. Instalação limpa (só serviços de assistência; sem produtos) — ver `docs/instalacao-vps.md` |
| **Primeiro admin (v5)** | Usuário **`admin`** com senha aleatória gerada na instalação (sem e-mail). Login por usuário; sem auto-cadastro — só um admin cria usuários (aba Usuários) |
| **Dados da loja (v5)** | Nome, WhatsApp, endereço, horário, Instagram etc. editáveis no admin (aba Loja); o site e a impressão da OS leem do backend (`GET /api/store-settings`) |
| **Produtos (admin)** | Criar/editar/excluir, com **foto** (upload JPG/PNG/WebP até 5 MB ou URL externa) |
| **Agente Muse** | Conta separada do Muse no celular da loja: recebe foto + dados + problema e cria a OS via API (`/api/agent/intake`) — ver `docs/agent-muse.md`. Se informar o IMEI, marca/modelo são preenchidos pela base TAC |
| **WhatsApp automático** | Evolution API avisa o cliente na abertura da OS e quando fica **pronto para retirada** — ver `docs/evolution-api.md` |
| **Admin** | Login JWT (usuário/senha), dashboard com vendas do dia/mês, OS por status e estoque baixo; troca de senha em `/admin` → Conta; usuários em `/admin` → Usuários; dados da loja em `/admin` → Loja |

## Arquitetura

```
oliveira-games/
├── backend/        FastAPI + SQLAlchemy + SQLite (DATABASE_URL, Postgres-ready)
│   ├── app/        main.py (API), models.py (Category, Product, Sale, OSHistory,
│   │               TacDevice, BudgetRequest, Service, OSServiceItem, OSPartItem,
│   │               CashEntry, PrinterSettings...), auth.py, evolution.py,
│   │               imei.py (consulta TAC offline), fourzerotwo.py (fallback),
│   │               cpf.py (validação de CPF), seed.py (37 produtos + taxonomia
│   │               + 14 serviços fixos + seed TAC)
│   ├── data/       tac_seed.csv (4.992 TACs reais — Osmocom + MoazEb)
│   └── scripts/    import_tac.py (importa a base TAC completa, ~290 mil)
├── frontend/       React + Vite + TypeScript (SPA)
│   └── public/logo.png   logo oficial sem fundo (PNG transparente)
├── docker-compose.yml   api + web (nginx) + caddy (HTTPS automático)
├── Caddyfile       domínio via ${DOMAIN} do .env (HTTPS automático)
├── install-vps.sh  instalação automática na VPS (pergunta o domínio, gera credenciais)
├── docs/           agent-muse.md, evolution-api.md, imei.md, impressora-termica.md, instalacao-vps.md
└── uploads/        fotos das OS e dos produtos (gitignored)
```

Sem serviços pagos obrigatórios para rodar: SQLite, Mercado Pago e Evolution
são opcionais — sem eles o site funciona, e a venda cai para a reserva no
WhatsApp e as notificações ficam registradas como `pending`.

## Rodar localmente

### Com Docker (recomendado)

```bash
cp .env.example .env
# edite o .env (pelo menos ADMIN_PASSWORD e JWT_SECRET)
docker compose up --build
# Site: http://localhost  ·  API: http://localhost/api/health
```

### Sem Docker (desenvolvimento)

```bash
# Backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp ../.env.example ../.env   # ou exporte as variáveis
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend (outro terminal)
cd frontend
npm install
npm run dev   # http://localhost:5173 (proxy /api → :8000)
```

## Primeiro acesso (admin)

O primeiro admin é criado automaticamente na primeira subida: usuário
**`admin`** com senha aleatória forte gerada na instalação. O
`install-vps.sh` mostra a senha **uma vez** no final (e salva em
`.admin-credentials`, chmod 600). **Troque a senha no primeiro acesso:**
entre em `/admin` → aba **Conta** → “Alterar senha”, ou use
`POST /api/admin/change-password` com o token JWT. Reinstalar nunca
sobrescreve a senha. Não existe auto-cadastro: novos usuários só são
criados por um admin logado (aba **Usuários**).

### Esqueci a senha do admin

Na VPS, dentro da pasta do projeto, rode o script de recuperação — ele
gera uma senha nova (sem caracteres ambíguos), atualiza o hash do `admin`
direto no banco **sem apagar nenhum dado** e testa o login com a senha
nova antes de dizer que deu certo:

```bash
cd /opt/oliveira-games
sudo bash reset-admin.sh
```

A senha nova é impressa uma vez no final (e salva em `.admin-credentials`,
chmod 600). Depois troque em `/admin` → aba **Conta** → “Alterar senha”.

> Se o reset falhar, atualize o código e rode de novo:
> `cd /opt/oliveira-games && git pull && docker compose up -d --build && sudo bash reset-admin.sh`

## Deploy na VPS (Ubuntu) — instalação automática

```bash
# 1. Aponte o DNS: oliveiragames.com.br → IP da VPS
# 2. Na VPS, rode o instalador (ele pergunta o domínio e gera as credenciais):
curl -fsSL https://raw.githubusercontent.com/andybq123/oliveira-games/main/install-vps.sh -o install-vps.sh
sudo bash install-vps.sh
# ou, não interativo:
sudo bash install-vps.sh --domain oliveiragames.com.br
```

Detalhes, pré-requisitos e solução de problemas: `docs/instalacao-vps.md`.

Atualizar depois: `cd /opt/oliveira-games && sudo bash install-vps.sh --domain oliveiragames.com.br`
(ou `git pull && docker compose up -d --build` — o instalador não apaga
o `.env`, o banco nem os uploads).

> **Atenção:** o Caddy só emite o certificado se o DNS já apontar para a VPS.
> Sem DNS, suba com o domínio comentado ou teste por IP primeiro.

## Testes

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest test_api.py -v
# Testes v1 + v2 + v3 + v4: health, produtos (lista/filtro/slug), categorias aninhadas
# e filtro por subcategoria, login + fluxo OS, protocolo único, pronto →
# notificação, histórico da OS, intake do agente, reserva WhatsApp,
# Mercado Pago sem token → 503, upload/exclusão de foto, venda no balcão,
# pedido online na lista de vendas, troca de senha, IMEI (Luhn, lookup no
# seed, miss com preenchimento manual, prioridade Osmocom, import dry-run),
# pedido de orçamento público (não abre OS), bloqueio de criação pública de OS,
# CPF (válido/inválido), serviços fixos (seed + CRUD), OS completa (serviços +
# peças + total, fluxo de status v4, baixa de estoque ao entregar), caixa
# (OS entregue+paga e venda paga geram lançamento, sem duplicar; resumo e
# ticket médio), impressão da OS (dados + CPF, sem CPF no lookup público) e
# configuração da impressora térmica
```

## Variáveis de ambiente (`.env`)

Ver `.env.example`. Resumo:

| Variável | Para quê |
|---|---|
| `DOMAIN`, `SITE_URL` | `oliveiragames.com.br` / `https://oliveiragames.com.br` |
| `DATABASE_URL` | SQLite padrão; Postgres opcional |
| `JWT_SECRET`, `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Login do painel `/admin` (usuário `admin` + senha gerada; `ADMIN_EMAIL` é opcional) |
| `SEED_DEMO` | `false` (padrão: instalação limpa, sem produtos) ou `true` (demonstração com os 37 produtos) |
| `AGENT_API_KEY` | Chave `X-Agent-Key` do agente Muse |
| `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET` | Mercado Pago (sem token → 503 + fallback WhatsApp) |
| `EVOLUTION_API_URL`, `EVOLUTION_API_KEY`, `EVOLUTION_INSTANCE` | WhatsApp automático |
| `WHATSAPP_NUMBER` | `5547991794545` (loja) |
| `FOURZEROTWO_API_KEY` | Fallback opcional de IMEI (vazio = só base local; ver `docs/imei.md`) |

## O que ainda precisa de credencial real

- **Mercado Pago:** `MP_ACCESS_TOKEN` de produção — sem ele, o botão de compra retorna 503 e o cliente usa a reserva no WhatsApp.
- **Evolution API:** URL + chave + instância conectada ao WhatsApp da loja — sem ela, as notificações ficam `pending` no banco e nada quebra.
- **Agente Muse:** `AGENT_API_KEY` — gerar uma chave longa e colocar na conta do Muse do celular da loja (ver `docs/agent-muse.md`).
- **FourZeroTwo (opcional):** só se quiser o fallback online de IMEI quando o TAC não existir na base local — 3 grátis/dia, depois US$ 0,012/consulta (ver `docs/imei.md`). Sem a chave, a consulta de IMEI continua funcionando offline.

## Status das APIs (v5)

| Endpoint | Descrição |
|---|---|
| `GET /api/health` | Saúde + o que está configurado (inclui nº de TACs) |
| `GET /api/categories` | Categorias aninhadas (com subcategorias) |
| `GET /api/products`, `GET /api/products/{slug}` | Catálogo público (filtros `category`, `subcategory`, `search`, `in_stock`) |
| `POST /api/orders/reserve-whatsapp` | Reserva → link `wa.me` |
| `POST /api/orders/mercadopago` | Preferência Mercado Pago |
| `GET /api/os/lookup?protocolo=OG-...` | Status público da OS + histórico (sem CPF, sem telefone) |
| `POST /api/budget-requests` | Pedido de orçamento público (**não** abre OS) |
| `POST /api/agent/intake`, `/api/agent/intake-json` | Intake do agente Muse (`X-Agent-Key`; preenche marca/modelo pelo IMEI) |
| `GET /api/admin/imei/lookup?imei=...` | Decodifica IMEI (admin/agente; local → FourZeroTwo) |
| `GET /api/admin/tac/status`, `POST /api/admin/tac/import` | Base TAC: contagens e importação completa |
| `GET/PATCH /api/admin/budget-requests` | Pedidos de orçamento |
| `POST /api/admin/login`, `POST /api/admin/change-password` | Auth do painel (JWT, login por usuário) |
| `GET /api/store-settings` | Dados públicos da loja (nome, WhatsApp, endereço, horário) |
| `GET/PUT /api/admin/store-settings` | Dados da loja (admin) |
| `GET/POST/PUT/DELETE /api/admin/users` | Usuários da loja (só admin; sem auto-cadastro) |
| `GET/POST/PUT/DELETE /api/admin/categories` | Taxonomia |
| `GET/POST/PUT/DELETE /api/admin/products`, `POST/DELETE .../photo` | Produtos + foto |
| `GET /api/admin/sales`, `POST /api/admin/sales`, `PATCH /api/admin/sales/{id}`, `PATCH /api/admin/orders/{id}` | Vendas balcão + online |
| `GET /api/admin/os`, `GET /api/admin/os/{id}`, `POST /api/admin/os`, `PATCH /api/admin/os/{id}`, `POST /api/admin/os/{id}/ready` | Assistência completa |
| `GET /api/admin/os/{id}/print` | Dados da OS para impressão térmica 80mm (2 vias) |
| `GET/POST/PUT/DELETE /api/admin/services` | Tabela de serviços fixos |
| `POST /api/admin/os/{id}/services`, `DELETE .../services/{item_id}` | Serviços de uma OS |
| `POST /api/admin/os/{id}/parts`, `DELETE .../parts/{item_id}` | Peças de uma OS |
| `GET/POST/PUT /api/admin/customers` | Clientes (CPF validado) |
| `GET /api/admin/cash`, `POST /api/admin/cash`, `GET /api/admin/cash/summary` | Caixa: lançamentos, manual e fechamento do dia |
| `GET/PUT /api/admin/printer` | Impressora térmica (nome, 80mm, auto-impressão, vias, QZ Tray) |
| `GET /api/admin/stats` | Resumo: vendas dia/mês, OS por status, estoque baixo |

> **Sem nota fiscal nesta versão.** O caixa registra receitas (OS e vendas) e
> despesas manuais, mas não emite NF-e/NFC-e — isso fica para uma próxima fase.

> **O cliente não abre OS pelo site.** Não existe endpoint público de criação
> de OS: a OS só é aberta pela loja (admin) ou pelo agente Muse. O site
> público só consulta o protocolo e pede orçamento.
