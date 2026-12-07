# Instalação na VPS — Oliveira Games (v5)

Instalação automática, com HTTPS, em um comando. O instalador pergunta o
domínio durante a instalação e gera as credenciais sozinho.

## Pré-requisitos

- VPS com **Ubuntu 22.04/24.04** (ou Debian 11/12), acesso root (sudo).
- **DNS do domínio apontando para o IP da VPS** (registro A) — sem isso o
  HTTPS não é emitido.
- Portas **80 e 443 abertas** no firewall da VPS.
- A logo da loja (`frontend/public/logo.png`, PNG sem fundo) já precisa
  estar no repositório — ela não vai pelo envio automático de arquivos de
  texto. Sem ela, o site usa a logo do Wix como fallback.

## Instalação (um comando)

```bash
sudo bash install-vps.sh
```

O script pergunta o domínio (ex.: `oliveiragames.com.br`) e faz o resto:

1. Instala Docker e Docker Compose (plugin) pelo **repositório oficial do
   Docker**, mais git, curl e openssl (se faltar).
2. Baixa o código para `/opt/oliveira-games` (ou atualiza, se já existir).
3. Cria o `.env` com:
   - `DOMAIN` = o domínio informado; `SITE_URL=https://<domínio>`.
   - `JWT_SECRET` e `AGENT_API_KEY` aleatórios.
   - Primeiro admin: usuário **`admin`** + senha aleatória forte de 16
     caracteres, salva em `ADMIN_PASSWORD` e em `.admin-credentials`
     (chmod 600, na pasta do projeto).
   - `SEED_DEMO=false` (instalação limpa — ver abaixo).
4. Sobe `docker compose up -d --build` (api + web + caddy).
5. Aguarda a API responder em `/api/health` e imprime o resumo: URL,
   usuário admin e a senha gerada **(mostrada uma vez — anote)**.

Uso não interativo (ex.: script de provisionamento):

```bash
sudo bash install-vps.sh --domain oliveiragames.com.br --dir /opt/oliveira-games
```

## Primeiro acesso

1. Abra `https://<seu-domínio>/admin`.
2. Entre com usuário **`admin`** e a senha impressa no final da instalação.
3. **Troque a senha**: Área da loja → Conta → Alterar senha.
4. Confira os dados da loja: Área da loja → **Loja** (nome, WhatsApp,
   endereço, horário, Instagram). Eles já vêm preenchidos com os dados
   reais da Oliveira Games — edite se algo mudar.
5. Crie outros usuários (se precisar): Área da loja → **Usuários**.
   Não existe auto-cadastro — só um admin cria usuários.
6. Cadastre os produtos: a instalação vem limpa, só com a tabela de
   serviços de assistência (14 serviços fixos com preços de exemplo).

## Esqueci a senha do admin

Na VPS, dentro da pasta do projeto, rode o script de recuperação. Ele
gera uma senha nova (sem caracteres ambíguos), atualiza o hash do usuário
`admin` direto no banco **sem apagar nenhum dado** (produtos, clientes,
OS, vendas e caixa ficam intactos), atualiza `ADMIN_PASSWORD` no `.env` e
em `.admin-credentials`, e testa o login com a senha nova:

```bash
cd /opt/oliveira-games
sudo bash reset-admin.sh
```

A senha nova é impressa uma vez no final. Depois troque em
Área da loja → Conta → Alterar senha. O script falha com mensagem clara
se o container da api não estiver rodando — suba o site primeiro
(`docker compose up -d`).

> **Se o reset falhar em silêncio ou der erro ao atualizar o banco:**
> o script usa só código que existe desde a v1, então ele funciona mesmo
> com o container desatualizado. Se ainda assim falhar, atualize o código
> e rode o reset de novo:
>
> ```bash
> cd /opt/oliveira-games && git pull && docker compose up -d --build
> sudo bash reset-admin.sh
> ```

## O que a instalação limpa traz (e o que não traz)

- **Traz:** taxonomia de categorias (Games, Celulares, PC Gamer, Áudio),
  tabela de serviços fixos (troca de bateria, tela, conector, limpeza de
  console, formatação etc.), base TAC de IMEI (Osmocom + MoazEb) e os
  dados da loja.
- **Não traz:** produtos, clientes, OS, vendas nem caixa. A loja cadastra
  o que é dela pelo admin.
- **Demonstração:** para subir com os 37 produtos do site antigo (Wix),
  coloque `SEED_DEMO=true` no `.env` antes da primeira subida (ou apague
  o banco `data/oliveira.db` e suba de novo com a variável ligada).

## Atualizar (reinstalar é seguro)

```bash
cd /opt/oliveira-games
sudo bash install-vps.sh --domain oliveiragames.com.br
```

O instalador faz `git pull`, rebuild e sobe de novo. **Não apaga** o `.env`
(nem a senha do admin), o banco de dados (`data/`) nem os uploads. Se o
domínio mudar, ele atualiza `DOMAIN` e `SITE_URL` no `.env` e o Caddy
emite o certificado novo automaticamente.

## Configurações depois da instalação

Edite `/opt/oliveira-games/.env` e rode `docker compose up -d` de novo:

| Variável | Para quê |
|---|---|
| `MP_ACCESS_TOKEN` | Venda online com Mercado Pago (sem ele, a venda cai para reserva no WhatsApp) |
| `EVOLUTION_API_URL`, `EVOLUTION_API_KEY` | WhatsApp automático (aviso de OS aberta e pronta) |
| `AGENT_API_KEY` | Agente Muse no celular da loja (cria OS pela API) |
| `FOURZEROTWO_API_KEY` | Fallback opcional de IMEI (a base local já funciona sem chave) |

Os dados de contato da loja (telefone, endereço, horário) **não** ficam no
`.env` — ficam no banco e são editados no admin (aba Loja).

## HTTPS

O Caddy lê `DOMAIN` do `.env` (`Caddyfile` usa `{$DOMAIN}`) e emite o
certificado Let's Encrypt automaticamente na primeira subida, desde que o
DNS já aponte para a VPS. Se o certificado falhar, confira o DNS e os
logs: `docker compose logs caddy`.

## Solução de problemas

```bash
cd /opt/oliveira-games
docker compose ps                    # containers no ar?
docker compose logs -f api           # logs da API (a senha NUNCA aparece em log)
docker compose logs -f caddy         # logs do HTTPS
curl -s http://127.0.0.1/api/health  # a API responde?
```

- **Senha do admin perdida / senha gerada não funciona no login:** a
  senha está em `/opt/oliveira-games/.admin-credentials` (chmod 600) e
  no `.env` (`ADMIN_PASSWORD`). Se nenhuma das duas funcionar, gere uma
  senha nova **sem apagar dados**: `cd /opt/oliveira-games &&
  sudo bash reset-admin.sh` (ver "Esqueci a senha do admin" acima). Um
  admin logado também redefine a senha de outro usuário na aba Usuários.
  A partir da v5.2 o instalador testa o login com a senha gerada antes
  de declarar sucesso, e as senhas geradas não têm caracteres ambíguos
  (sem 0, O, 1, l, I).
- **Domínio errado:** edite `DOMAIN` e `SITE_URL` no `.env` e rode
  `docker compose up -d` (o Caddy reemite o certificado).
- **Instalação sem Docker na máquina de desenvolvimento:** o
  `docker-compose.yml` é só YAML-válido; o deploy real precisa de Docker
  na VPS (o instalador instala, se faltar).
- **`E: Unable to locate package docker-compose-plugin`:** esse erro é
  da versão antiga do instalador, que tentava instalar `docker.io
  docker-compose-plugin` direto dos repositórios do Ubuntu. O pacote
  `docker-compose-plugin` **não existe** nos repositórios do Ubuntu — só
  no repositório oficial do Docker (`download.docker.com`). A versão
  corrigida do `install-vps.sh` já resolve isso: ela adiciona o
  repositório oficial do Docker (chave GPG em
  `/etc/apt/keyrings/docker.asc`, lista em
  `/etc/apt/sources.list.d/docker.list`) e instala `docker-ce`,
  `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin` e
  `docker-compose-plugin` de lá. Se mesmo assim o plugin não vier, o
  instalador baixa o binário standalone do Compose v2 para
  `/usr/local/lib/docker/cli-plugins/docker-compose`. Para corrigir, é
  só baixar a versão nova do instalador e rodar de novo — ele reaproveita
  o que já instalou:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/andybq123/oliveira-games/main/install-vps.sh -o install-vps.sh
  sudo bash install-vps.sh --domain oliveiragames.com.br
  ```
  Se o Docker já existe na VPS (ex.: `docker.io`) mas o Compose falta, o
  instalador instala só o plugin, sem trocar o engine. A instalação do
  Docker agora tem saída visível — se falhar de novo, o motivo aparece
  na tela em vez de ser escondido.
