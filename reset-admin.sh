#!/usr/bin/env bash
# Oliveira Games — redefinir a senha do admin (v5.4).
#
# Uso (na VPS, dentro da pasta do projeto):
#   cd /opt/oliveira-games && sudo bash reset-admin.sh [--dir /opt/oliveira-games]
#
# O que ele faz:
#   1. Gera uma senha nova, sem caracteres ambíguos (sem 0, O, 1, l, I).
#   2. Atualiza o hash do usuário `admin` DIRETAMENTE no banco, usando
#      SÓ imports que existem desde a v1 (hash_password, SessionLocal,
#      AdminUser) — NÃO depende do helper reset_admin_password (v5.2),
#      porque o container da api pode estar com o código desatualizado
#      (foi o que matou o reset em silêncio na v5.2). Nenhum erro aqui
#      pode abortar o script sem mensagem: o exec é guardado por `if !`.
#      NÃO recria o banco nem apaga nenhum dado (produtos, clientes, OS,
#      vendas e caixa ficam intactos).
#   3. Atualiza ADMIN_PASSWORD no .env e em .admin-credentials (chmod 600).
#   4. Testa o login com a senha nova — só diz que deu certo se o login
#      funcionar de verdade.
#   5. Imprime a nova senha UMA vez. Troque depois em Área da loja > Conta.
#
# Pré-requisitos: rodar como root, na pasta do projeto, com o container
# da api rodando (`docker compose ps`).
set -euo pipefail

INSTALL_DIR="/opt/oliveira-games"

while [ $# -gt 0 ]; do
  case "$1" in
    --dir) INSTALL_DIR="${2:-}"; shift 2 ;;
    --dir=*) INSTALL_DIR="${1#--dir=}"; shift ;;
    -h|--help)
      echo "Uso: sudo bash reset-admin.sh [--dir /opt/oliveira-games]"
      exit 0 ;;
    *) echo "Opção desconhecida: $1" >&2; exit 1 ;;
  esac
done

if [ "$(id -u)" -ne 0 ]; then
  echo "ERRO: rode como root (sudo bash reset-admin.sh)." >&2
  exit 1
fi
if [ ! -f "$INSTALL_DIR/docker-compose.yml" ]; then
  echo "ERRO: não achei $INSTALL_DIR/docker-compose.yml." >&2
  echo "Rode dentro da pasta do projeto ou passe --dir /caminho/do/projeto." >&2
  exit 1
fi
cd "$INSTALL_DIR"

# --- 0. conserta valores quebrados no .env ("<redacted>") e reinicia a api ---
if [ -f .env ] && grep -q '<redacted>' .env; then
  echo "== Consertando valores inválidos no .env..."
  sed -i -e 's|^DATABASE_URL=<redacted>.*|DATABASE_URL=sqlite:///./data/oliveira.db|' \
         -e 's|^\([A-Z_]*\)=<redacted>.*|\1=|' .env
  docker compose up -d --force-recreate api
  sleep 5
fi

# --- 1. a api precisa estar rodando (é nela que o hash é atualizado) ---
if ! docker compose ps --services --status running 2>/dev/null | grep -qx 'api'; then
  if ! docker compose exec -T api true 2>/dev/null; then
    echo "ERRO: o container da api não está rodando." >&2
    echo "Suba o site primeiro: docker compose up -d" >&2
    exit 1
  fi
fi

ADMIN_USERNAME="$(grep '^ADMIN_USERNAME=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' || true)"
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
DOMAIN="$(grep '^DOMAIN=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' || true)"
DOMAIN="${DOMAIN:-oliveiragames.com.br}"

# --- 2. senha nova, sem caracteres ambíguos (sem 0, O, 1, l, I) ---
random_password() {
  local pw="" chunk=""
  while [ "${#pw}" -lt 16 ]; do
    chunk="$(openssl rand -base64 32 2>/dev/null | tr -d '/+=0O1lI\n')" \
      || { echo "ERRO: não consegui gerar a senha (openssl falhou)." >&2; exit 1; }
    pw="$pw$chunk"
  done
  printf '%s' "${pw:0:16}"
}
NEW_PASSWORD="$(random_password)"

# --- 3. atualizar o hash no banco (só imports da v1 — nunca o helper v5.2) ---
# O container da api pode rodar QUALQUER versão instalada (ex.: v5.1, sem
# reset_admin_password). Por isso o python embutido usa só hash_password,
# SessionLocal e AdminUser, que existem desde a v1, e replica a lógica do
# helper: busca por username, cai para o primeiro admin, cria se não houver.
# O exec é guardado por `if !` — se falhar, imprime ERRO + logs e sai 1;
# nada aqui pode morrer em silêncio por causa do `set -e`.
echo "== Redefinindo a senha do usuário '$ADMIN_USERNAME' no banco..."
if ! docker compose exec -T -e RESET_USER="$ADMIN_USERNAME" -e RESET_PASS="$NEW_PASSWORD" api python -c '
import os
from app.auth import hash_password
from app.database import SessionLocal
from app.models import AdminUser
db = SessionLocal()
try:
    user = db.query(AdminUser).filter(AdminUser.username == os.environ["RESET_USER"]).first()
    fallback = False
    if not user:
        user = db.query(AdminUser).filter(AdminUser.is_admin.is_(True)).order_by(AdminUser.id).first()
        fallback = user is not None
    if not user:
        user = AdminUser(username=os.environ["RESET_USER"], email=None,
                         password_hash=hash_password(os.environ["RESET_PASS"]),
                         name="Admin Oliveira Games", is_admin=True, active=True)
        db.add(user)
    else:
        user.password_hash = hash_password(os.environ["RESET_PASS"])
        user.active = True
        # v5.4: renomeia o admin antigo para o usuario mostrado no final,
        # senao a senha nova so funcionaria com o username antigo.
        if fallback or not user.username:
            user.username = os.environ["RESET_USER"]
    db.commit()
    db.refresh(user)
    print("OK " + (user.username or "?"))
finally:
    db.close()
'; then
  echo "ERRO: não consegui atualizar a senha no banco." >&2
  echo "O container da api pode estar com o código desatualizado." >&2
  echo "Atualize o código e rode o reset de novo:" >&2
  echo "  cd $INSTALL_DIR && git pull && docker compose up -d --build" >&2
  echo "Últimas linhas do log da api:" >&2
  docker compose logs --tail=50 api >&2 || true
  exit 1
fi

# --- 4. atualizar .env e .admin-credentials (chmod 600) ---
if grep -q '^ADMIN_PASSWORD=' .env; then
  sed -i "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$NEW_PASSWORD|" .env
else
  printf 'ADMIN_PASSWORD=%s\n' "$NEW_PASSWORD" >> .env
fi
chmod 600 .env
cat > .admin-credentials <<EOF
Oliveira Games — senha do admin redefinida em $(date -u +%Y-%m-%dT%H:%M:%SZ)
URL: https://$DOMAIN
Usuário: $ADMIN_USERNAME
Senha: $NEW_PASSWORD
Troque a senha depois: Área da loja > Conta > Alterar senha.
EOF
chmod 600 .admin-credentials

# --- 5. provar que o login funciona com a senha nova ---
echo "== Testando o login com a senha nova..."
login_ok=0
if curl -fsS -o /dev/null --resolve "$DOMAIN:443:127.0.0.1" \
    -X POST "https://$DOMAIN/api/admin/login" \
    -H 'Content-Type: application/json' \
    -d "{\"username\":\"$ADMIN_USERNAME\",\"password\":\"$NEW_PASSWORD\"}" 2>/dev/null; then
  login_ok=1
elif curl -fsSL -o /dev/null -H "Host: $DOMAIN" \
    -X POST "http://127.0.0.1/api/admin/login" \
    -H 'Content-Type: application/json' \
    -d "{\"username\":\"$ADMIN_USERNAME\",\"password\":\"$NEW_PASSWORD\"}" 2>/dev/null; then
  login_ok=1
fi
if [ "$login_ok" -ne 1 ]; then
  echo "ERRO: a senha foi trocada no banco, mas o teste de login falhou." >&2
  echo "Veja os logs da api: docker compose logs -f api" >&2
  exit 1
fi

echo ""
echo "=============================================================="
echo "  Senha do admin redefinida com sucesso"
echo "  Site:    https://$DOMAIN"
echo "  Usuário: $ADMIN_USERNAME"
echo "  Senha:   $NEW_PASSWORD"
echo "  (Também salva em $INSTALL_DIR/.admin-credentials, chmod 600.)"
echo "  Troque a senha depois: Área da loja > Conta > Alterar senha."
echo "=============================================================="
