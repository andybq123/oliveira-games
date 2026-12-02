# Consulta de IMEI — base TAC offline (v3)

No cadastro de um aparelho na assistência, a loja informa **apenas o IMEI**.
O sistema valida o IMEI, extrai o TAC (primeiros 8 dígitos) e preenche
marca e modelo automaticamente — sem custo por consulta e sem depender de
internet na hora do atendimento.

## Fontes (ordem de consulta)

1. **Osmocom TAC Database** — https://tacdb.osmocom.org/ — licença
   **CC-BY-SA 3.0** — fonte principal; vence em caso de conflito.
   Export: `https://tacdb.osmocom.org/export/tacdb.csv`
   (o servidor fecha a conexão TLS em alguns proxies — o importador tenta
   HTTPS primeiro e cai para `http://tacdb.osmocom.org/export/tacdb.csv`).
2. **MoazEb tac-database** — https://github.com/MoazEb/tac-database —
   licença **MIT** — fonte complementar.
   Arquivo: `https://raw.githubusercontent.com/MoazEb/tac-database/main/tac_full.csv`
   (colunas `Brand,TAC,SPECS`, ~275.864 linhas).

Atribuição: a área administrativa (Assistência → Base TAC) mostra as duas
fontes e licenças. Ao redistribuir a base Osmocom, mantenha a atribuição
CC-BY-SA 3.0.

## O que vem no repositório

- `backend/data/tac_seed.csv` — seed com **4.992 TACs reais** extraídos dos
  dois arquivos acima (Apple, Samsung, Xiaomi, POCO, Motorola, Realme,
  Oppo, Huawei, Vivo, Google, Honor, OnePlus, Sony, Nokia, LG, HTC, Asus,
  Lenovo, Infinix, Tecno, TCL, ZTE). Nenhum TAC foi inventado. Inclui todos
  os 170 TACs do iPhone 14 Pro Max (A2651/A2893/A2894/A2895/A2896, 2022),
  que são exclusivos do MoazEb — a consulta cai para o MoazEb quando a
  Osmocom não tem o TAC.
  O seed é carregado automaticamente na primeira inicialização, quando a
  tabela `tac_devices` está vazia.
- `backend/scripts/import_tac.py` — importa a base **completa** (~290 mil
  TACs únicos após dedup: ~22,5 mil Osmocom + ~269 mil MoazEb).
  Idempotente (upsert por TAC). Uso:
  ```bash
  cd backend
  python scripts/import_tac.py            # baixa e importa tudo
  python scripts/import_tac.py --dry-run  # só baixa e conta
  python scripts/import_tac.py --limit 1000
  python scripts/import_tac.py --from-dir /tmp/oliveira-tac-import
  ```
  Também há o botão **“Importar base completa”** na área administrativa
  (Assistência → Base TAC), que roda o mesmo import em segundo plano, e
  `GET /api/admin/tac/status` com as contagens por fonte.
- Os CSVs completos (~12 MB MoazEb + ~3 MB Osmocom) **não** vão para o
  repositório: são baixados na hora do import.

## Fluxo no cadastro da OS (admin e agente Muse)

1. A loja digita só o IMEI (15 dígitos).
2. O sistema valida o formato e o dígito verificador (Luhn). IMEI inválido
   → erro 400 com a mensagem.
3. Consulta a base local pelo TAC. Achou → preenche marca, modelo e tipo.
4. Não achou → tenta o fallback FourZeroTwo (abaixo), se configurado.
5. Se ninguém conhecer o TAC → erro 404 com
   “Aparelho não encontrado pelo IMEI — preencha marca e modelo manualmente”
   e os campos de marca/modelo ficam liberados para preenchimento manual.
   O cadastro da OS **nunca** é bloqueado por causa do IMEI.

Endpoints (admin ou agente — **não** públicos):
- `GET /api/admin/imei/lookup?imei=...` → `{tac, brand, model, specs, source, manual_fill}`
- `GET /api/admin/tac/status` → `{total, by_source, fourzerotwo_configured, sources}`
- `POST /api/admin/tac/import` → inicia o import completo em segundo plano

## Fallback opcional: FourZeroTwo

- Endpoint: `GET https://fourzerotwo.si/v1/imei/decode?imei={IMEI}`, header
  `X-API-Key`.
- Chave **somente** na variável de ambiente `FOURZEROTWO_API_KEY`
  (ver `.env.example`). Nunca vai para o código, para o site ou para o Git.
- Custo: 3 decodificações gratuitas por dia; depois **US$ 0,012 por
  consulta, cobrado mesmo quando o TAC não é encontrado**. Por isso a
  consulta local vem sempre primeiro e o IMEI é validado antes.
- A resposta só identifica marca/modelo/tipo — não verifica roubo,
  bloqueio de operadora, garantia ou iCloud/activation-lock.
