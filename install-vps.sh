#!/usr/bin/env bash
# Oliveira Games — instalação automática na VPS (v5).
#
# Uso:
#   sudo bash install-vps.sh [--domain oliveiragames.com.br] [--dir /opt/oliveira-games]
#   # ou, sem argumentos, o script PERGUNTA o domínio durante a instalação.
#
# O que ele faz (idempotente — pode rodar de novo para atualizar):
#   1. Instala Docker + Docker Compose (plugin), git, curl e openssl (Ubuntu/Debian).
#   2. Baixa/atualiza o código em /opt/oliveira-games (git clone ou git pull).
#   3. Cria o .env com o domínio informado, JWT_SECRET e AGENT_API_KEY
#      aleatórios e o primeiro admin (usuário `admin` + senha aleatória forte).
#      Rodar de novo NÃO apaga as credenciais nem o banco de dados.
#   4. Sobe os containers (api + web + caddy) e aguarda a API responder.
#   5. Imprime a URL, o usuário admin e a senha gerada (UMA vez).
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

# --- 2. dependências (Ubuntu/Debian) ---
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl openssl ca-certificates >/dev/null
if ! command -v docker >/dev/null 2>&1; then
  echo "== Instalando Docker..."
  apt-get install -y -qq docker.io docker-compose-plugin >/dev/null
fi
systemctl enable --now docker >/dev/null 2>&1 || true
docker compose version >/dev/null || { echo "ERRO: Docker Compose não disponível." >&2; exit 1; }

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
  # 16 caracteres alfanuméricos (sem / + = para não quebrar o .env)
  openssl rand -base64 18 | tr -d '/+=' | head -c 16
}
if [ ! -f .env ]; then
  echo "== Criando .env (credenciais geradas automaticamente)..."
  ADMIN_PASSWORD="$(random_password)"
  cat > .env <<EOF
# Oliveira Games — gerado por install-vps.sh em $(date -u +%Y-%m-%dT%H:%M:%SZ).
# NUNCA commite este arquivo. Guarde a senha do admin com cuidado.
DOMAIN=$DOMAIN
SITE_URL=https://$DOMAIN
DATABASE_URL=<redacted>
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$ADMIN_PASSWORD
JWT_SECRET=$(random_hex 32)
AGENT_API_KEY=$(random_hex 24)
SEED_DEMO=false
MP_ACCESS_TOKEN=
MP_WEBHOOK_SECRET=
EVOLUTION_API_URL=
EVOLUTION_API_KEY=<redacted>
EVOLUTION_INSTANCE=oliveira-games
WHATSAPP_NUMBER=5547991794545
FOURZEROTWO_API_KEY=<redacted>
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

# --- 7. resumo (a senha só aparece se foi gerada nesta instalação) ---
echo ""
echo "=============================================================="
echo "  Oliveira Games instalado"
echo "  Site:  https://$DOMAIN"
echo "  API:   https://$DOMAIN/api/health"
echo "  Admin: https://$DOMAIN/admin"
if [ -f .admin-credentials ] && grep -q "^Senha: " .admin-credentials; then
  echo ""
  echo "  Primeiro acesso (guarde e troque a senha depois):"
  sed -n 's/^Usuário: /  Usuário: /p; s/^Senha: /  Senha:   /p' .admin-credentials
  echo "  (Também salvo em $INSTALL_DIR/.admin-credentials, chmod 600.)"
else
  echo "  Usuário admin: o mesmo da instalação anterior (a senha não mudou)."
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
