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

## O que o sistema faz (v3)

| Área | Recurso |
|---|---|
| **Landing page pública** | Logo oficial sem fundo (`frontend/public/logo.png`), hero, catálogo por categoria/subcategoria, busca, selo de estoque, garantia; **tema claro e escuro** com alternância no topo (segue a preferência do sistema; salva a escolha) |
| **Taxonomia** | Games > Jogos, Acessórios, Controles, Consoles · Celulares > Novos, Seminovos, Carregadores · PC Gamer > Computadores, Acessórios · Áudio > Caixas de som, Fones, Outros — gerenciável no admin |
| **Acompanhar OS** | Cartão em destaque na landing page (“Acompanhe seu reparo”) com campo de protocolo + botão fixo no topo; página `/acompanhar` com linha do tempo do reparo, sem expor telefone. **O cliente NÃO abre OS**: o site público só consulta |
| **Assistência (pública)** | Seção com exatamente 2 ações: **Solicitar orçamento** (WhatsApp com mensagem pronta, ou o formulário de pedido de orçamento — que NÃO abre OS) e **Consultar OS** (protocolo + status) |
| **Consulta de IMEI (admin/agente)** | No cadastro do aparelho, informe só o IMEI: o sistema preenche marca/modelo pela base TAC offline (Osmocom + MoazEb). Se o TAC não existir, erro claro e preenchimento manual — ver `docs/imei.md` |
| **Venda online** | Comprar com **Mercado Pago** (checkout) ou **reservar pelo WhatsApp** (gera link `wa.me`) |
| **Vendas (admin)** | Venda no balcão (produtos, quantidade, total automático, pagamento dinheiro/pix/cartão/MP) + pedidos online na mesma lista, com confirmação/cancelamento |
| **Assistência (admin)** | OS com busca (protocolo/cliente/telefone/aparelho), filtro por status, detalhe com histórico, diagnóstico, valores, observações internas e fotos; “pronto” dispara o aviso no WhatsApp; nova OS com consulta de IMEI; pedidos de orçamento; base TAC (status + importação completa) |
| **Produtos (admin)** | Criar/editar/excluir, com **foto** (upload JPG/PNG/WebP até 5 MB ou URL externa) |
| **Agente Muse** | Conta separada do Muse no celular da loja: recebe foto + dados + problema e cria a OS via API (`/api/agent/intake`) — ver `docs/agent-muse.md`. Se informar o IMEI, marca/modelo são preenchidos pela base TAC |
| **WhatsApp automático** | Evolution API avisa o cliente na abertura da OS e quando fica **pronto para retirada** — ver `docs/evolution-api.md` |
| **Admin** | Login JWT (e-mail/senha), dashboard com vendas do dia/mês, OS por status e estoque baixo; troca de senha em `/admin` → Conta |

## Arquitetura

```
oliveira-games/
├── backend/        FastAPI + SQLAlchemy + SQLite (DATABASE_URL, Postgres-ready)
│   ├── app/        main.py (API), models.py (Category, Product, Sale, OSHistory,
│   │               TacDevice, BudgetRequest...), auth.py, evolution.py,
│   │               imei.py (consulta TAC offline), fourzerotwo.py (fallback),
│   │               seed.py (37 produtos + taxonomia + seed TAC)
│   ├── data/       tac_seed.csv (4.992 TACs reais — Osmocom + MoazEb)
│   └── scripts/    import_tac.py (importa a base TAC completa, ~290 mil)
├── frontend/       React + Vite + TypeScript (SPA)
│   └── public/logo.png   logo oficial sem fundo (PNG transparente)
├── docker-compose.yml   api + web (nginx) + caddy (HTTPS automático)
├── Caddyfile       oliveiragames.com.br
├── docs/           agent-muse.md, evolution-api.md, imei.md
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

O admin inicial é criado automaticamente na primeira subida a partir de
`ADMIN_EMAIL` / `ADMIN_PASSWORD` do `.env` (padrão: `admin@oliveiragames.com.br`).
**Troque a senha no primeiro acesso:** entre em `/admin` → aba **Conta** →
“Alterar senha”, ou use `POST /api/admin/change-password` com o token JWT.
Nunca deixe a senha padrão em produção.

## Deploy na VPS (Ubuntu)

```bash
# 1. Na VPS
sudo apt update && sudo apt install -y docker.io docker-compose-plugin git
# 2. Aponte o DNS: oliveiragames.com.br → IP da VPS
# 3. Clone e suba
git clone https://github.com/andybq123/oliveira-games.git
cd oliveira-games
cp .env.example .env
nano .env   # preencha JWT_SECRET, ADMIN_PASSWORD, AGENT_API_KEY e (quando tiver) MP + Evolution
docker compose up -d --build
docker compose logs -f caddy   # confirme o certificado HTTPS
curl https://oliveiragames.com.br/api/health
```

Atualizar depois: `git pull && docker compose up -d --build`.

> **Atenção:** o Caddy só emite o certificado se o DNS já apontar para a VPS.
> Sem DNS, suba com o domínio comentado ou teste por IP primeiro.

## Testes

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest test_api.py -v
# Testes v1 + v2 + v3: health, produtos (lista/filtro/slug), categorias aninhadas
# e filtro por subcategoria, login + fluxo OS, protocolo único, pronto →
# notificação, histórico da OS, intake do agente, reserva WhatsApp,
# Mercado Pago sem token → 503, upload/exclusão de foto, venda no balcão,
# pedido online na lista de vendas, troca de senha, IMEI (Luhn, lookup no
# seed, miss com preenchimento manual, prioridade Osmocom, import dry-run),
# pedido de orçamento público (não abre OS) e bloqueio de criação pública de OS
```

## Variáveis de ambiente (`.env`)

Ver `.env.example`. Resumo:

| Variável | Para quê |
|---|---|
| `DOMAIN`, `SITE_URL` | `oliveiragames.com.br` / `https://oliveiragames.com.br` |
| `DATABASE_URL` | SQLite padrão; Postgres opcional |
| `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Login do painel `/admin` |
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

## Status das APIs (v3)

| Endpoint | Descrição |
|---|---|
| `GET /api/health` | Saúde + o que está configurado (inclui nº de TACs) |
| `GET /api/categories` | Categorias aninhadas (com subcategorias) |
| `GET /api/products`, `GET /api/products/{slug}` | Catálogo público (filtros `category`, `subcategory`, `search`, `in_stock`) |
| `POST /api/orders/reserve-whatsapp` | Reserva → link `wa.me` |
| `POST /api/orders/mercadopago` | Preferência Mercado Pago |
| `GET /api/os/lookup?protocolo=OG-...` | Status público da OS + histórico |
| `POST /api/budget-requests` | Pedido de orçamento público (**não** abre OS) |
| `POST /api/agent/intake`, `/api/agent/intake-json` | Intake do agente Muse (`X-Agent-Key`; preenche marca/modelo pelo IMEI) |
| `GET /api/admin/imei/lookup?imei=...` | Decodifica IMEI (admin/agente; local → FourZeroTwo) |
| `GET /api/admin/tac/status`, `POST /api/admin/tac/import` | Base TAC: contagens e importação completa |
| `GET/PATCH /api/admin/budget-requests` | Pedidos de orçamento |
| `POST /api/admin/login`, `POST /api/admin/change-password` | Auth do painel (JWT) |
| `GET/POST/PUT/DELETE /api/admin/categories` | Taxonomia |
| `GET/POST/PUT/DELETE /api/admin/products`, `POST/DELETE .../photo` | Produtos + foto |
| `GET /api/admin/sales`, `POST /api/admin/sales`, `PATCH /api/admin/sales/{id}`, `PATCH /api/admin/orders/{id}` | Vendas balcão + online |
| `GET /api/admin/os`, `GET /api/admin/os/{id}`, `POST /api/admin/os`, `PATCH /api/admin/os/{id}`, `POST /api/admin/os/{id}/ready` | Assistência completa |
| `GET /api/admin/stats` | Resumo: vendas dia/mês, OS por status, estoque baixo |

> **O cliente não abre OS pelo site.** Não existe endpoint público de criação
> de OS: a OS só é aberta pela loja (admin) ou pelo agente Muse. O site
> público só consulta o protocolo e pede orçamento.
