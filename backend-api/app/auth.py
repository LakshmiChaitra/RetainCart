import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.commerce_models import Account, AccountSession, ProjectOrder, ProjectOrderLine

COOKIE = 'retaincart_session'
_rate_lock = threading.Lock()
_failures = defaultdict(list)


def password_hash(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 400_000).hex()
    return f'pbkdf2_sha256$400000${salt}${digest}'


def password_matches(password, encoded):
    try:
        algorithm, rounds, salt, expected = encoded.split('$')
        if algorithm != 'pbkdf2_sha256':
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def guard_origin(request: Request):
    origin = request.headers.get('origin')
    if origin and origin not in settings.ALLOWED_ORIGINS and urlsplit(origin).netloc != request.headers.get('host'):
        raise HTTPException(403, 'This request origin is not allowed.')


def get_optional_account(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE)
    if not token or len(token) > 200:
        return None
    session = db.get(AccountSession, hashlib.sha256(token.encode()).hexdigest())
    if not session or session.expires_at <= datetime.now(timezone.utc).replace(tzinfo=None):
        return None
    return db.get(Account, session.account_id)


def require_account(account=Depends(get_optional_account)):
    if account is None:
        raise HTTPException(401, 'Please sign in to continue.')
    return account


def require_customer(account=Depends(require_account)):
    if account.role != 'customer':
        raise HTTPException(403, 'A customer account is required.')
    return account


def require_merchant(account=Depends(require_account)):
    if account.role != 'merchant':
        raise HTTPException(403, 'A merchant account is required.')
    return account


def customer_history(db, account_id):
    lines = db.query(ProjectOrderLine).join(ProjectOrder).filter(
        ProjectOrder.account_id == account_id, ProjectOrder.status == 'delivered').all()
    purchased = sum(line.quantity for line in lines)
    returned = sum(line.returned_quantity for line in lines)
    return dict(delivered_items=purchased, returned_items=returned,
                return_rate=round(returned / purchased, 4) if purchased else None,
                order_count=db.query(ProjectOrder).filter_by(account_id=account_id).count())


def public_account(db, account):
    return dict(id=account.id, name=account.name, email=account.email,
                role=account.role, history=customer_history(db, account.id))


class Credentials(BaseModel):
    model_config = ConfigDict(extra='forbid')
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('Enter a valid email address.')
        return value


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=80)

    @field_validator('name')
    @classmethod
    def clean_name(cls, value):
        if not value.strip():
            raise ValueError('Enter your name.')
        return value.strip()


def start_session(db, account, response):
    token = secrets.token_urlsafe(32)
    db.query(AccountSession).filter(AccountSession.expires_at < datetime.now(timezone.utc).replace(tzinfo=None)).delete()
    db.add(AccountSession(token_hash=hashlib.sha256(token.encode()).hexdigest(),
                          account_id=account.id, expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7)))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=7*24*3600, httponly=True,
                        secure=settings.COOKIE_SECURE, samesite='lax', path='/')
    return public_account(db, account)


def bootstrap_accounts(db):
    # Only server-configured accounts can become merchants. Registration is customer-only.
    for role in ['customer', 'merchant']:
        prefix = f'BOOTSTRAP_{role.upper()}'
        email, password = os.getenv(prefix + '_EMAIL'), os.getenv(prefix + '_PASSWORD')
        if not email or not password:
            continue
        if len(password) < 12:
            raise ValueError('Bootstrap passwords must contain at least 12 characters.')
        if not db.query(Account).filter_by(email=email.strip().lower()).first():
            db.add(Account(id=str(uuid4()), email=email.strip().lower(),
                           name=os.getenv(prefix + '_NAME', role.title()),
                           password_hash=password_hash(password), role=role))
    db.commit()


router = APIRouter(prefix='/api/v1/auth', tags=['Accounts'])


@router.post('/register', dependencies=[Depends(guard_origin)])
def register(data: Registration, response: Response, db: Session = Depends(get_db)):
    account = Account(id=str(uuid4()), email=data.email, name=data.name,
                      password_hash=password_hash(data.password), role='customer')
    db.add(account)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'An account with that email already exists.')
    return start_session(db, account, response)


@router.post('/login', dependencies=[Depends(guard_origin)])
def login(data: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    key = ((request.client.host if request.client else 'unknown'), data.email)
    now = time.monotonic()
    with _rate_lock:
        if len(_failures) > 2048:
            _failures.clear()
        _failures[key] = [t for t in _failures[key] if now-t < 900]
        if len(_failures[key]) >= 8:
            raise HTTPException(429, 'Too many attempts. Please try again later.')
    account = db.query(Account).filter_by(email=data.email).first()
    valid = password_matches(data.password, account.password_hash) if account else password_matches(data.password, 'pbkdf2_sha256$400000$'+'00'*16+'$'+'00'*32)
    if not account or not valid:
        with _rate_lock:
            _failures[key].append(now)
        raise HTTPException(401, 'Email or password is incorrect.')
    with _rate_lock:
        _failures.pop(key, None)
    return start_session(db, account, response)


@router.get('/me')
def me(account=Depends(require_account), db: Session = Depends(get_db)):
    return public_account(db, account)


@router.post('/logout', dependencies=[Depends(guard_origin)])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE)
    if token:
        session = db.get(AccountSession, hashlib.sha256(token.encode()).hexdigest())
        if session:
            db.delete(session)
            db.commit()
    response.delete_cookie(COOKIE, path='/', secure=settings.COOKIE_SECURE, httponly=True, samesite='lax')
    return {'ok': True}
