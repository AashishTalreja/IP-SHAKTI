import os
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
from jose import JWTError, jwt
from .query_log import _get_conn

# Constants
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-secret-key-change-in-prod")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

def verify_password(plain_password, hashed_password):
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def get_password_hash(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_user(email: str, password: str, name: str, organization: str, language: str):
    hashed_password = get_password_hash(password)
    conn = _get_conn()
    try:
        cursor = conn.execute("""
            INSERT INTO users (email, hashed_password, name, organization, language, is_verified, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (email, hashed_password, name, organization, language, 1, datetime.utcnow().isoformat()))
        conn.commit()
        return cursor.lastrowid
    except Exception as e:
        # e.g. IntegrityError for duplicate email
        raise e

def get_user_by_email(email: str):
    conn = _get_conn()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        return dict(row)
    return None

def verify_user_email(email: str):
    conn = _get_conn()
    conn.execute("UPDATE users SET is_verified = 1 WHERE email = ?", (email,))
    conn.commit()


# Public demo account, shown on the login page so reviewers can try the app
# without signing up. Override or disable (DEMO_EMAIL="") via environment.
DEMO_EMAIL = os.environ.get("DEMO_EMAIL", "demo@ipshakti.app")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "demo1234")


def ensure_demo_user() -> None:
    if not DEMO_EMAIL or get_user_by_email(DEMO_EMAIL):
        return
    try:
        create_user(DEMO_EMAIL, DEMO_PASSWORD, "Demo User", "IP-SHAKTI Demo", "English")
    except Exception:
        pass  # another worker created it first
