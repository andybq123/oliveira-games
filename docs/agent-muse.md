# Agente Muse — abertura de OS pelo celular da loja

## Ideia

Uma **segunda conta do Muse** roda no celular da loja. O atendente:

1. Tira fotos do aparelho do cliente (até 5).
2. Manda os dados do cliente + o problema (texto ou voz) para o Muse.
3. O Muse interpreta e chama a API de intake do site.
4. O sistema cria o cliente (se não existir) e a OS com protocolo `OG-AAAA-NNNN`.
5. O cliente recebe o protocolo no WhatsApp (via Evolution API) e acompanha em
   `https://oliveiragames.com.br/acompanhar?protocolo=OG-...`.

## Configuração

No servidor (`.env`):

```bash
AGENT_API_KEY=<chave longa gerada com secrets.token_urlsafe(32)>
SITE_URL=https://oliveiragames.com.br
```

A chave **nunca** vai para o Git. Ela fica só no `.env` da VPS e na conta do Muse
do celular da loja.

## API de intake

### JSON (sem fotos)

```bash
curl -X POST https://oliveiragames.com.br/api/agent/intake-json \
  -H "X-Agent-Key: $AGENT_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_name": "Maria Silva",
    "customer_phone": "(47) 99999-0001",
    "customer_email": "maria@exemplo.com",
    "device_type": "celular",
    "brand": "Samsung",
    "model": "Galaxy A54",
    "serial_imei": "3588...",
    "problem": "Tela trincada após queda; touch falhando na parte inferior.",
    "price_estimate": 350.00
  }'
```

Resposta:

```json
{ "protocol": "OG-2026-0001", "os_id": 1, "status": "recebido",
  "lookup_url": "https://oliveiragames.com.br/acompanhar?protocolo=OG-2026-0001" }
```

### Multipart (com fotos, até 5)

```bash
curl -X POST https://oliveiragames.com.br/api/agent/intake \
  -H "X-Agent-Key: $AGENT_API_KEY" \
  -F "customer_name=Maria Silva" \
  -F "customer_phone=(47) 99999-0001" \
  -F "device_type=celular" -F "brand=Samsung" -F "model=Galaxy A54" \
  -F "problem=Tela trincada após queda" \
  -F "photos=@/caminho/foto1.jpg" -F "photos=@/caminho/foto2.jpg"
```

Fotos salvas em `uploads/os/OG-2026-0001/foto-1.jpg` e servidas em `/uploads/...`.

`device_type`: `celular` | `console` | `computador` | `outro`.

## Prompt / comportamento do agente (cole na conta do Muse do celular)

> Você é o atendente da Oliveira Games (Brusque/SC). Quando o atendente da loja
> te mandar fotos de um aparelho + nome, telefone e problema do cliente:
>
> 1. Identifique o aparelho nas fotos (marca, modelo, tipo: celular/console/computador)
>    e descreva o defeito visível, sem inventar o que não dá para ver.
> 2. Peça os dados que faltarem (nome completo, telefone com DDD, problema).
>    Nunca invente dados do cliente.
> 3. Chame `POST /api/agent/intake` (ou `/intake-json` sem fotos) com
>    `X-Agent-Key` e os dados coletados.
> 4. Responda ao atendente com o protocolo gerado e o link de acompanhamento,
>    ex.: "OS OG-2026-0001 aberta para Maria Silva — Galaxy A54, tela trincada.
>    Acompanhar em https://oliveiragames.com.br/acompanhar?protocolo=OG-2026-0001".
> 5. Nunca altere o status de uma OS nem apague nada. Só a loja, no painel
>    `/admin`, muda status (e é isso que dispara o aviso de "pronto" no WhatsApp).

## Fluxo completo

```
Cliente na loja → fotos + dados → Muse (celular) → POST /api/agent/intake
  → OS OG-... criada → Evolution avisa o cliente no WhatsApp
  → loja repara → status "pronto" no /admin → Evolution avisa "pronto p/ retirada"
  → cliente retira → status "entregue"
```
