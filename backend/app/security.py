import hashlib, secrets, time
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, select
from .db import get_db
from .models import User, UserSession

def hash_password(value):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',value.encode(),salt.encode(),200000).hex()
def verify_password(value, stored):
    salt,digest=stored.split(':')
    return secrets.compare_digest(digest,hashlib.pbkdf2_hmac('sha256',value.encode(),salt.encode(),200000).hex())
def create_session(user_id, db):
    token=secrets.token_urlsafe(32)
    token_hash=hashlib.sha256(token.encode()).hexdigest()
    expires_at=time.time()+28800
    db.execute(delete(UserSession).where(UserSession.expires_at <= time.time()))
    db.add(UserSession(token_hash=token_hash,user_id=user_id,expires_at=expires_at))
    db.commit()
    return token
def delete_session(token, db):
    if token:
        token_hash=hashlib.sha256(token.encode()).hexdigest()
        db.execute(delete(UserSession).where(UserSession.token_hash == token_hash))
        db.commit()
def session_user(token,db):
    if not token: return None
    token_hash=hashlib.sha256(token.encode()).hexdigest()
    session=db.scalar(select(UserSession).where(UserSession.token_hash == token_hash, UserSession.expires_at > time.time()))
    if not session: return None
    user=db.get(User,session.user_id)
    return user if user and user.active else None
def current_user(request:Request,db=Depends(get_db)):
    user=session_user(request.cookies.get('session'),db)
    if not user: raise HTTPException(401,'Please sign in to continue')
    return user
def roles(*allowed):
    def check(user=Depends(current_user)):
        if user.role not in allowed: raise HTTPException(403,'Your role cannot perform this operation')
        return user
    return check
