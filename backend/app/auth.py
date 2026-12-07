"""Admin auth: PBKDF2 password hash + JWT (PyJWT). No bcrypt dependency."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import AdminUser

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60 * 12
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return hmac.compare_digest(h, dk.hex())


def create_token(username: str) -> str:
    """JWT cujo `sub` é o username do usuário (v5: login por usuário)."""
    exp = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": username, "exp": exp}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _find_user(db: Session, subject: str):
    """Busca por username (v5) ou, para compatibilidade com tokens antigos,
    por e-mail. Retorna None quando não encontra."""
    user = db.query(AdminUser).filter(AdminUser.username == subject).first()
    if user:
        return user
    return db.query(AdminUser).filter(AdminUser.email == subject).first()


def get_current_admin(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AdminUser:
    if not creds:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token ausente")
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        subject = payload.get("sub")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
    user = _find_user(db, subject) if subject else None
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin não encontrado")
    if not user.active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário desativado")
    return user


def require_admin(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
    """Só usuários com is_admin (gestão de usuários e da loja)."""
    if not admin.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Apenas um administrador pode fazer isso")
    return admin


def admin_label(admin: AdminUser) -> str:
    """Identificação do usuário para histórico e caixa (username > e-mail)."""
    return admin.username or admin.email or "admin"


def ensure_admin(db: Session) -> AdminUser:
    """Garante o primeiro admin (v5): usuário `admin` com senha gerada.

    - Se já existir QUALQUER usuário, NUNCA sobrescreve senha nem cria outro.
    - Usuários antigos (só e-mail, sem username) ganham o username do
      e-mail (ou `admin`) na migração — sem tocar na senha.
    - Se não existir ninguém: cria `admin` com a senha de ADMIN_PASSWORD,
      ou, sem ela, uma senha aleatória forte. A senha NUNCA é impressa
      em log (o instalador install-vps.sh já gera e mostra essa senha).
    """
    username = os.environ.get("ADMIN_USERNAME", "admin") or "admin"
    if db.query(AdminUser).count() > 0:
        # Migração suave de instalações antigas (login por e-mail, v4).
        legacy = db.query(AdminUser).filter(AdminUser.username.is_(None)).all()
        for user in legacy:
            base = (user.email or "admin").split("@")[0] or "admin"
            candidate = base
            n = 2
            while db.query(AdminUser).filter(AdminUser.username == candidate).first():
                candidate = f"{base}{n}"
                n += 1
            user.username = candidate
        if legacy:
            db.commit()
        return db.query(AdminUser).order_by(AdminUser.id).first()
    password = os.environ.get("ADMIN_PASSWORD") or ""
    generated = False
    if not password:
        password = secrets.token_urlsafe(12)  # ~16 caracteres
        generated = True
    user = AdminUser(username=username,
                     email=os.environ.get("ADMIN_EMAIL") or None,
                     password_hash=hash_password(password),
                     name="Admin Oliveira Games", is_admin=True, active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    if generated:
        # NUNCA imprimir a senha em log: ela já foi entregue pelo instalador
        # (install-vps.sh) e salva em .admin-credentials (chmod 600).
        print("Admin criado (primeiro acesso). Senha em .admin-credentials.", flush=True)
    return user


def reset_admin_password(db: Session, username: str, new_password: str) -> AdminUser:
    """Redefine a senha de um admin sem apagar nenhum dado (v5.2).

    Usado pelo `reset-admin.sh` da VPS ("esqueci a senha do admin").
    - Procura o usuário pelo username (ex.: `admin`).
    - Se não achar, usa o primeiro admin ativo (migração de instalações
      antigas, sem username) e dá a ele o username pedido.
    - Se não existir nenhum usuário, cria o admin do zero.
    - Sempre reativa o usuário (active=True) e commita.
    Nunca imprime a senha.
    """
    user = db.query(AdminUser).filter(AdminUser.username == username).first()
    fallback = False
    if not user:
        user = (db.query(AdminUser).filter(AdminUser.is_admin.is_(True))
                .order_by(AdminUser.id).first())
        fallback = user is not None
    if not user:
        user = AdminUser(username=username, email=None,
                         password_hash=hash_password(new_password),
                         name="Admin Oliveira Games", is_admin=True, active=True)
        db.add(user)
    else:
        user.password_hash = hash_password(new_password)
        user.active = True
        # v5.4: o admin antigo pode ter ganho outro username na migração
        # (ex.: parte do e-mail). Ele passa a se chamar `username`, senão a
        # senha nova não funciona com o usuário que o script mostra.
        if fallback or not user.username:
            user.username = username
    db.commit()
    db.refresh(user)
    return user
