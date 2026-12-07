#!/usr/bin/env bash
# Oliveira Games — instalação automática na VPS (v5).
#
# Uso:
#   sudo bash install-vps.sh [--domain oliveiragames.com.br] [--dir /opt/oliveira-games]
#   # ou, sem argumentos, o script PERGUNTA o domínio durante a instalação.
#
# O que ele faz (idempotente — pode rodar de novo para atualizar):
#   1. Instala Docker + Docker Compose (plugin) pelo repositório OFICIAL do
#      Docker, git, curl e openssl (Ubuntu/Debian).
#   2. Baixa/atualiza o código em /opt/oliveira-games (git clone ou git pull).
#   3. Cria o .env com o domínio informado, JWT_SECRET e AGENT_API_KEY
#      aleatórios e o primeiro admin (usuário `admin` + senha aleatória forte).
#      Rodar de novo NÃO apaga as credenciais nem o banco de dados.
#   4. Sobe os containers (api + web + caddy), aguarda a API responder e
#      TESTA o login do admin com a senha do .env — se o login falhar,
#      a instalação aborta em vez de dizer que deu certo (v5.2).
#   5. Imprime a URL, o usuário admin e a senha gerada (UMA vez, lida do .env).
#
# Pré-requisitos: VPS Ubuntu 22.04/24.04 (ou Debian 11/12), DNS do domínio
# apontando para o IP da VPS e portas 80/443 abertas. O Caddy obtém o
# certificado HTTPS automaticamente (Let's Encrypt) com o domínio informado.
# Detalhes: docs/instalacao-vps.md
set -euo pipefail

DOMAIN=""
INSTALL_DIR="/opt/oliveira-games"
REPO_URL="https://github.com/andybq123/oliveira-games.git"

while [ $# -gt 0 ]; do
  case "$1" in
    --domain) DOMAIN="${2:-}"; shift 2 ;;
    --domain=*) DOMAIN="${1#--domain=}"; shift ;;
    --dir) INSTALL_DIR="${2:-}"; shift 2 ;;
    --dir=*) INSTALL_DIR="${1#--dir=}"; shift ;;
    --repo) REPO_URL="${2:-}"; shift 2 ;;
    -h|--help)
      echo "Uso: sudo bash install-vps.sh [--domain <dominio>] [--dir <pasta>]"
      echo "Sem --domain, o domínio é perguntado durante a instalação."
      exit 0 ;;
    *) echo "Opção desconhecida: $1" >&2; exit 1 ;;
  esac
done

# --- 0. precisa ser root ---
if [ "$(id -u)" -ne 0 ]; then
  echo "ERRO: rode como root (sudo bash install-vps.sh)." >&2
  exit 1
fi

# --- 1. domínio (perguntado se não veio por flag) ---
valid_domain() {
  # validação simples: algo.com.br / sub.dominio.com — sem espaços nem /
  printf '%s' "$1" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,}$'
}
while [ -z "$DOMAIN" ]; do
  printf 'Domínio do site (ex.: oliveiragames.com.br): '
  read -r DOMAIN
  if ! valid_domain "$DOMAIN"; then
    echo "Domínio inválido. Use o formato nome.com.br (sem http://, sem /)."
    DOMAIN=""
  fi
done

echo ""
echo "== Oliveira Games — instalação em $INSTALL_DIR =="
echo "== Domínio: $DOMAIN"

# --- 2. Docker + Docker Compose (repositório OFICIAL do Docker) ---
# O pacote docker-compose-plugin NÃO existe nos repositórios do Ubuntu —
# só no repositório oficial do Docker. Instalar `docker.io
# docker-compose-plugin` direto do Ubuntu quebra com:
#   E: Unable to locate package docker-compose-plugin
# Por isso o Docker vem do repositório oficial (docs.docker.com).
export DEBIAN_FRONTEND=noninteractive

# Detecta SO e codename (ex.: ubuntu/noble, ubuntu/jammy, debian/bookworm).
OS_ID="$(. /etc/os-release && printf '%s' "${ID:-}")"
OS_CODENAME="$(. /etc/os-release && printf '%s' "${VERSION_CODENAME:-}")"
if [ -z "$OS_CODENAME" ]; then
  OS_CODENAME="$(lsb_release -cs 2>/dev/null || true)"
fi
case "$OS_ID" in
  ubuntu|debian) ;;
  *)
    echo "ERRO: este instalador só suporta Ubuntu ou Debian (detectado: '${OS_ID:-desconhecido}')." >&2
    echo "Instale o Docker manualmente e rode o instalador de novo: https://docs.docker.com/engine/install/" >&2
    exit 1 ;;
esac
if [ -z "$OS_CODENAME" ]; then
  echo "ERRO: não consegui detectar o codename da distribuição (ex.: noble, jammy, bookworm)." >&2
  echo "Instale o Docker manualmente e rode o instalador de novo: https://docs.docker.com/engine/install/" >&2
  exit 1
fi

compose_ok() { docker compose version >/dev/null 2>&1; }

# apt-get update e instalações aqui são VISÍVEIS de propósito: se os
# repositórios estiverem quebrados ou um pacote faltar, o erro aparece.
echo "== Atualizando a lista de pacotes..."
apt-get update
apt-get install -y git curl openssl ca-certificates gnupg

if command -v docker >/dev/null 2>&1 && compose_ok; then
  echo "== Docker + Docker Compose já instalados — seguindo."
else
  if command -v docker >/dev/null 2>&1; then
    echo "== Docker existe, mas o plugin Compose não — instalando o Compose..."
  else
    echo "== Instalando o Docker pelo repositório oficial..."
  fi

  # Repositório oficial do Docker (chave GPG + lista de pacotes).
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/${OS_ID}/gpg" -o /etc/apt/keyrings/docker.asc \
    || { echo "ERRO: não consegui baixar a chave GPG do Docker (https://download.docker.com/linux/${OS_ID}/gpg)." >&2
         echo "Confira a internet/DNS da VPS e rode o instalador de novo." >&2; exit 1; }
  chmod a+r /etc/apt/keyrings/docker.asc
  printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/%s %s stable\n' \
    "$(dpkg --print-architecture)" "$OS_ID" "$OS_CODENAME" > /etc/apt/sources.list.d/docker.list

  echo "== Atualizando a lista de pacotes (repositório do Docker)..."
  apt-get update

  echo "== Instalando Docker + Compose (saída visível — se falhar, o motivo aparece acima)..."
  if command -v docker >/dev/null 2>&1; then
    # Docker já existe (ex.: docker.io do Ubuntu): tenta só o plugin, sem
    # trocar o engine que já funciona. Se o apt não conseguir, o binário
    # standalone do Compose abaixo resolve sem mexer no Docker.
    apt-get install -y docker-compose-plugin \
      || echo "AVISO: não consegui instalar o plugin via apt — tentando o binário standalone do Compose..."
  else
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin \
      || echo "AVISO: a instalação pelo repositório oficial falhou — tentando o binário standalone do Compose..."
  fi
fi
systemctl enable --now docker >/dev/null 2>&1 || true

# Fallback: binário standalone do Compose v2 (versão fixa e conhecida).
# Cobre o caso em que o plugin não veio pelo apt (repositório indisponível,
# docker.io antigo, etc.). Não serve sozinho: sem o engine do Docker, nada
# feito — nesse caso o instalador aborta com instruções claras.
if ! compose_ok; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "ERRO: o Docker não foi instalado." >&2
    echo "Instale manualmente pelo repositório oficial e rode o instalador de novo:" >&2
    echo "  https://docs.docker.com/engine/install/ubuntu/  (ou /debian/)" >&2
    exit 1
  fi
  echo "== Plugin Compose ausente — baixando o binário standalone do Compose v2..."
  COMPOSE_VERSION="v2.27.0"
  COMPOSE_ARCH="$(uname -m)"
  case "$COMPOSE_ARCH" in
    x86_64) COMPOSE_ARCH="x86_64" ;;
    aarch64|arm64) COMPOSE_ARCH="aarch64" ;;
    *)
      echo "ERRO: arquitetura '$COMPOSE_ARCH' sem binário standalone conhecido do Compose." >&2
      echo "Instale o plugin manualmente: https://docs.docker.com/compose/install/standalone/" >&2
      exit 1 ;;
  esac
  mkdir -p /usr/local/lib/docker/cli-plugins
  if curl -fsSL "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-${COMPOSE_ARCH}" \
      -o /usr/local/lib/docker/cli-plugins/docker-compose; then
    chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
  else
    echo "ERRO: não consegui baixar o Compose standalone do GitHub." >&2
  fi
fi

if ! compose_ok; then
  echo "ERRO: Docker Compose não disponível mesmo após as tentativas." >&2
  echo "O que tentar manualmente:" >&2
  echo "  1. docker compose version   # confere se o plugin Compose existe" >&2
  echo "  2. Instale o Docker pelo repositório oficial: https://docs.docker.com/engine/install/ubuntu/" >&2
  echo "  3. Ou baixe o binário standalone em https://github.com/docker/compose/releases" >&2
  echo "     para /usr/local/lib/docker/cli-plugins/docker-compose (chmod +x)." >&2
  echo "Depois rode o instalador de novo — ele reaproveita o que já instalou." >&2
  exit 1
fi
echo "== Docker: $(docker --version) | Compose: $(docker compose version)"

# --- 3. código ---
if [ -d "$INSTALL_DIR/.git" ]; then
  echo "== Atualizando o código em $INSTALL_DIR..."
  git -C "$INSTALL_DIR" pull --ff-only || git -C "$INSTALL_DIR" pull
else
  echo "== Baixando o código para $INSTALL_DIR..."
  mkdir -p "$(dirname "$INSTALL_DIR")"
  git clone "$REPO_URL" "$INSTALL_DIR"
fi
cd "$INSTALL_DIR"
mkdir -p data uploads

# --- 4. .env (cria uma vez; reinstalar NÃO apaga as credenciais) ---
random_hex() { openssl rand -hex "${1:-32}"; }
random_password() {
  # 16 caracteres alfanuméricos SEM caracteres ambíguos (sem 0, O, 1, l, I),
  # para não haver confusão na hora de digitar a senha gerada.
  local pw="" chunk=""
  while [ "${#pw}" -lt 16 ]; do
    chunk="$(openssl rand -base64 32 | tr -d '/+=0O1lI\n')"
    pw="$pw$chunk"
  done
  printf '%s' "${pw:0:16}"
}
# v5.5: .env antigos podem ter valores quebrados ("<redacted>") — conserta sem apagar nada
if [ -f .env ] && grep -q '<redacted>' .env; then
  echo "== Consertando valores inválidos no .env..."
  sed -i -e 's|^DATABASE_URL=<redacted>.*|DATABASE_URL=sqlite:///./data/oliveira.db|' \
         -e 's|^\([A-Z_]*\)=<redacted>.*|\1=|' .env
fi
if [ ! -f .env ]; then
  echo "== Criando .env (credenciais geradas automaticamente)..."
  ADMIN_PASSWORD="$(random_password)"
  cat > .env <<EOF
# Oliveira Games — gerado por install-vps.sh em $(date -u +%Y-%m-%dT%H:%M:%SZ).
# NUNCA commite este arquivo. Guarde a senha do admin com cuidado.
DOMAIN=$DOMAIN
SITE_URL=https://$DOMAIN
DATABASE_URL=sqlite:///./data/oliveira.db
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$ADMIN_PASSWORD
JWT_SECRET=$(random_hex 32)
AGENT_API_KEY=$(random_hex 24)
SEED_DEMO=false
MP_ACCESS_TOKEN=
MP_WEBHOOK_SECRET=
EVOLUTION_API_URL=
EVOLUTION_API_KEY=
EVOLUTION_INSTANCE=oliveira-games
WHATSAPP_NUMBER=5547991794545
FOURZEROTWO_API_KEY=
EOF
  chmod 600 .env
  # Credenciais do primeiro acesso (também impressas no final).
  cat > .admin-credentials <<EOF
Oliveira Games — primeiro acesso (gerado em $(date -u +%Y-%m-%dT%H:%M:%SZ))
URL: https://$DOMAIN
Usuário: admin
Senha: $ADMIN_PASSWORD
Troque a senha no primeiro acesso: Área da loja > Conta > Alterar senha.
Depois configure no .env: MP_ACCESS_TOKEN, EVOLUTION_API_URL, EVOLUTION_API_KEY e AGENT_API_KEY.
EOF
  chmod 600 .admin-credentials
  echo "   .env criado (chmod 600). A senha do admin está em .admin-credentials (chmod 600)."
else
  echo "== .env já existe — mantendo as credenciais (não sobrescrevo a senha do admin)."
  # Atualiza só o domínio, caso tenha mudado.
  if grep -q '^DOMAIN=' .env; then
    sed -i "s|^DOMAIN=.*|DOMAIN=$DOMAIN|" .env
  else
    printf 'DOMAIN=%s\n' "$DOMAIN" >> .env
  fi
  if grep -q '^SITE_URL=' .env; then
    sed -i "s|^SITE_URL=.*|SITE_URL=https://$DOMAIN|" .env
  else
    printf 'SITE_URL=https://%s\n' "$DOMAIN" >> .env
  fi
  # Garante as chaves novas da v5 (sem tocar nas existentes).
  grep -q '^ADMIN_USERNAME=' .env || printf 'ADMIN_USERNAME=admin\n' >> .env
  grep -q '^SEED_DEMO=' .env || printf 'SEED_DEMO=false\n' >> .env
fi

# --- 5. subir ---
echo "== Subindo os containers (docker compose up -d --build)..."
docker compose up -d --build

# --- 6. aguardar a API ---
echo "== Aguardando a API responder (até 2 minutos)..."
ok=0
for i in $(seq 1 24); do
  if curl -fsS -o /dev/null "http://127.0.0.1/api/health" 2>/dev/null; then
    ok=1
    break
  fi
  sleep 5
done
if [ "$ok" -ne 1 ]; then
  echo "AVISO: a API não respondeu em http://127.0.0.1/api/health."
  echo "Veja os logs com: docker compose -f $INSTALL_DIR/docker-compose.yml logs -f api"
else
  echo "== API respondendo."
fi

# --- 6b. testar o login de verdade com as credenciais geradas ---
# A senha é lida do .env (fonte única da verdade) — o que é testado aqui
# é exatamente o que foi salvo no banco na criação do admin.
echo "== Testando o login do admin com a senha gerada..."
LOGIN_USER="$(grep '^ADMIN_USERNAME=' .env | cut -d= -f2- | tr -d '\r' || true)"
LOGIN_USER="${LOGIN_USER:-admin}"
LOGIN_PASS="$(grep '^ADMIN_PASSWORD=' .env | cut -d= -f2- | tr -d '\r' || true)"
login_ok=0
if [ -n "$LOGIN_PASS" ]; then
  # --resolve faz o domínio apontar para a própria VPS (funciona mesmo
  # antes do DNS propagar); o Caddy só responde pelo domínio, não por IP.
  if curl -fsS -o /dev/null --resolve "$DOMAIN:443:127.0.0.1" \
      -X POST "https://$DOMAIN/api/admin/login" \
      -H 'Content-Type: application/json' \
      -d "{\"username\":\"$LOGIN_USER\",\"password\":\"$LOGIN_PASS\"}" 2>/dev/null; then
    login_ok=1
  elif curl -fsSL -o /dev/null -H "Host: $DOMAIN" \
      -X POST "http://127.0.0.1/api/admin/login" \
      -H 'Content-Type: application/json' \
      -d "{\"username\":\"$LOGIN_USER\",\"password\":\"$LOGIN_PASS\"}" 2>/dev/null; then
    login_ok=1
  fi
fi
if [ "$login_ok" -ne 1 ]; then
  echo "ERRO: o site subiu, mas o LOGIN do admin FALHOU com a senha do .env." >&2
  echo "Não considere a instalação concluída. Gere uma senha nova com:" >&2
  echo "  cd $INSTALL_DIR && sudo bash reset-admin.sh" >&2
  exit 1
fi
echo "== Login do admin testado com sucesso (usuário $LOGIN_USER)."

# --- 7. resumo (a senha é lida do .env — fonte única da verdade) ---
echo ""
echo "=============================================================="
echo "  Oliveira Games instalado"
echo "  Site:  https://$DOMAIN"
echo "  API:   https://$DOMAIN/api/health"
echo "  Admin: https://$DOMAIN/admin"
PRINT_USER="$(grep '^ADMIN_USERNAME=' .env | cut -d= -f2- | tr -d '\r' || true)"
PRINT_USER="${PRINT_USER:-admin}"
PRINT_PASS="$(grep '^ADMIN_PASSWORD=' .env | cut -d= -f2- | tr -d '\r' || true)"
if [ -n "$PRINT_PASS" ]; then
  echo ""
  echo "  Primeiro acesso (guarde e troque a senha depois):"
  echo "  Usuário: $PRINT_USER"
  echo "  Senha:   $PRINT_PASS"
  echo "  (Também salvo em $INSTALL_DIR/.admin-credentials, chmod 600.)"
else
  echo "  Usuário admin: $PRINT_USER (a senha não mudou)."
fi
echo ""
echo "  Próximos passos:"
echo "  - Troque a senha do admin: Área da loja > Conta > Alterar senha."
echo "  - Configure no .env (e rode 'docker compose up -d' de novo):"
echo "      MP_ACCESS_TOKEN (venda online), EVOLUTION_API_URL e"
echo "      EVOLUTION_API_KEY (WhatsApp) e AGENT_API_KEY (agente Muse)."
echo "  - Cadastre os produtos no admin — a instalação vem limpa, só com"
echo "    a tabela de serviços de assistência."
echo "=============================================================="
