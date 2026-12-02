# Evolution API — WhatsApp da loja

## O que faz

- **OS criada** → o cliente recebe no WhatsApp: "Sua OS OG-... foi aberta" + link de acompanhamento.
- **OS marcada como pronta** (no `/admin`) → o cliente recebe: "Seu aparelho está pronto para retirada!" + endereço e horário.
- Sem Evolution configurada, **nada quebra**: a notificação fica registrada no banco
  como `pending` (tabela `notifications`, visível em `GET /api/admin/notifications`)
  e o fluxo da OS continua normal.

## Subir a Evolution API (na mesma VPS ou em outro servidor)

Opção rápida com Docker (verifique a versão atual no repositório oficial da Evolution API):

```bash
docker run -d --name evolution -p 8080:8080 \
  -e AUTHENTICATION_API_KEY="sua-chave-da-evolution" \
  -e DATABASE_ENABLED=true \
  atendai/evolution-api:latest
```

Depois, no painel da Evolution, crie uma instância (ex.: `oliveira-games`) e conecte
o WhatsApp da loja escaneando o QR Code. **Use o número da loja (47) 99179-4545.**

## Configuração no Oliveira Games (`.env`)

```bash
EVOLUTION_API_URL=http://localhost:8080
EVOLUTION_API_KEY=sua-chave-da-evolution
EVOLUTION_INSTANCE=oliveira-games
WHATSAPP_NUMBER=5547991794545
SITE_URL=https://oliveiragames.com.br
```

> Se a Evolution estiver em outro servidor, troque `EVOLUTION_API_URL` pelo endereço
> dela (ex.: `https://evolution.seudominio.com.br`).

## Endpoint usado

`POST {EVOLUTION_API_URL}/message/sendText/{EVOLUTION_INSTANCE}` com header
`apikey: {EVOLUTION_API_KEY}` e corpo:

```json
{ "number": "5547999990001", "text": "Olá Maria! ..." }
```

O número do cliente é normalizado para só dígitos (código do país + DDD + número).
Implementação: `backend/app/evolution.py` (`send_text`, `os_created_message`, `os_ready_message`).

## Testar

```bash
curl -X POST http://localhost:8080/message/sendText/oliveira-games \
  -H "apikey: $EVOLUTION_API_KEY" -H "Content-Type: application/json" \
  -d '{"number": "5547991794545", "text": "Teste Oliveira Games"}'
```

Depois confira `GET /api/health` → `evolution_configured: true`.
