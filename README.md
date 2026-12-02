# Oliveira Games e Telefonia 🎮📱

Loja de games e assistência técnica em Brusque/SC — site novo, moderno, pronto
para o domínio **oliveiragames.com.br**.

Loja de família desde 2012. Venda de consoles, jogos, PCs gamer e celulares
novos e seminovos, com assistência técnica própria (celular, console e
computador) e orçamento imediato.

- **Endereço:** Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC — CEP 88350-010 (próximo à Lemus Calçados)
- **WhatsApp:** (47) 99179-4545 · **E-mail:** oliveirabqx1717@gmail.com
- **Instagram:** [@oliveirabqx](https://www.instagram.com/oliveirabqx/)
- **Horário:** seg–sex 08–18h · sáb 08–15h · dom e feriados fechado

## O que o sistema faz

| Área | Recurso |
|---|---|
| **Loja** | Catálogo com filtros por categoria, busca, preço ou "Consultar", selo de estoque, garantia |
| **Venda online** | Comprar com **Mercado Pago** (checkout) ou **reservar pelo WhatsApp** (gera link `wa.me`) |
| **Assistência** | Abertura de OS com **protocolo** `OG-AAAA-NNNN` (ex.: `OG-2026-0001`), sequencial e único |
| **Acompanhar OS** | Página pública `/acompanhar` — cliente consulta o status pelo protocolo, sem expor telefone |
| **Agente Muse** | Conta separada do Muse no celular da loja: recebe foto + dados + problema e cria a OS via API (`/api/agent/intake`) — ver `docs/agent-muse.md` |
| **WhatsApp automático** | Evolution API avisa o cliente na abertura da OS e quando fica **pronto para retirada** — ver `docs/evolution-api.md` |
| **Admin** | Login JWT, dashboard, produtos (CRUD) e OS (troca de status; "pronto" dispara o aviso) |

## Arquitetura

```
oliveira-games/
├── backend/        FastAPI + SQLAlchemy + SQLite (DATABASE_URL, Postgres-ready)
│   └── app/        main.py (API), models.py, auth.py, evolution.py, seed.py
├── frontend/       React + Vite + TypeScript (SPA)
├── docker-compose.yml   api + web (nginx) + caddy (HTTPS automático)
├── Caddyfile       oliveiragames.com.br
├── docs/           agent-muse.md, evolution-api.md
└── uploads/        fotos das OS (gitignored)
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

Admin inicial: `ADMIN_EMAIL` / `ADMIN_PASSWORD` do `.env` (troque a senha!).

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
# 7 testes: health, produtos (lista/filtro/slug), login + fluxo OS,
# protocolo único, pronto → notificação, intake do agente, reserva WhatsApp,
# Mercado Pago sem token → 503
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

## O que ainda precisa de credencial real

- **Mercado Pago:** `MP_ACCESS_TOKEN` de produção — sem ele, o botão de compra retorna 503 e o cliente usa a reserva no WhatsApp.
- **Evolution API:** URL + chave + instância conectada ao WhatsApp da loja — sem ela, as notificações ficam `pending` no banco e nada quebra.
- **Agente Muse:** `AGENT_API_KEY` — gerar uma chave longa e colocar na conta do Muse do celular da loja (ver `docs/agent-muse.md`).

## Status das APIs

| Endpoint | Descrição |
|---|---|
| `GET /api/health` | Saúde + o que está configurado |
| `GET /api/products`, `GET /api/products/{slug}` | Catálogo público |
| `POST /api/orders/reserve-whatsapp` | Reserva → link `wa.me` |
| `POST /api/orders/mercadopago` | Preferência Mercado Pago |
| `GET /api/os/lookup?protocolo=OG-...` | Status público da OS |
| `POST /api/agent/intake`, `/api/agent/intake-json` | Intake do agente Muse (`X-Agent-Key`) |
| `POST /api/admin/login` + `/api/admin/*` | Painel da loja (JWT) |
