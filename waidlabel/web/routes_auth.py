"""Anmelden, eigenes Konto, Benutzerverwaltung."""

import ipaddress
import json
from datetime import datetime, timezone
from typing import Any

import webauthn
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor, ResidentKeyRequirement, UserVerificationRequirement,
)

from .. import __version__, auth
from ..access import user_data
from ..auth import Login
from ..db import get_db
from ..models import AuthEvent, Location, LoginLink, LoginSession, Passkey, PasswordLogin, PrintJob, Setting, Store, User
from ..schemas import (
    AccountOut, AuthEventOut, AuthState, ConfirmIn, LinkIn, LinkOut, LinkPasskey, LinkPassword, LinkProfile, Me, NewLink,
    NewPasskey, NewPasswordIn, NewUser, PasskeyAnswer, PasskeyOptions, PasswordIn, ProfileIn, RecoveryOut, SessionOut,
    TotpOut, UserIn, UserOut, UserPatch,
)
from .safejson import SafeRoute
from .security import COOKIE_PLAIN, COOKIE_SECURE, current_login, load_login, require_admin, require_fresh

router = APIRouter(route_class=SafeRoute, prefix="/api", tags=["Anmeldung"])

WRONG = "Benutzername, Passwort oder Code stimmt nicht"
WRONG_PASSKEY = "Der Passkey wurde nicht akzeptiert"
MAX_PASSKEYS = 20


def _ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _limit(request: Request, name: str | None = None) -> None:
    try:
        auth.by_ip.hit(auth.ip_key(_ip(request)))
        if name is not None:
            auth.by_name.hit(name)
    except auth.TooManyAttempts as e:
        raise HTTPException(429, "Zu viele Versuche. Bitte in 15 Minuten noch einmal probieren.", headers={"Retry-After": "900"}) from e


def _me(user: User) -> Me:
    return Me(id=user.id, username=user.username, display_name=user.display_name, role=user.role)


def _user(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Benutzer nicht gefunden")
    return user


# ------------------------------------------------------------------ Cookie


def _sign_in(db: Session, request: Request, response: Response, user: User, how: str) -> None:
    """Neue Sitzung samt Protokoll; der Aufrufer schreibt fest"""
    token = auth.start_session(db, user, _ip(request), request.headers.get("user-agent", ""))
    auth.record(db, "login", _ip(request), user, detail=how)
    # Origin kommt vom Browser selbst: gilt auch, wenn dem Proxy (noch) nicht vertraut wird
    secure = request.url.scheme == "https" or request.headers.get("origin", "").startswith("https://")
    response.delete_cookie(COOKIE_PLAIN, path="/", httponly=True, samesite="lax")
    response.set_cookie(
        COOKIE_SECURE if secure else COOKIE_PLAIN, token, max_age=auth.SESSION_IDLE,
        path="/", secure=secure, httponly=True, samesite="lax",
    )


# ------------------------------------------------------------------ Passkeys


def _site(db: Session, request: Request, first: bool = False) -> str:
    """Adresse, an die Passkeys gebunden werden. Beim Einrichten des ersten Kontos die gerade verwendete."""
    origin = auth.app_origin(db)
    here = auth.origin_of(request.headers.get("origin", ""))
    host = (auth.urlsplit(here).hostname or "") if here else ""
    if not origin and (host == "localhost" or (first and here.startswith("https://"))):
        origin = here
    host = auth.urlsplit(origin).hostname or ""
    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    if not origin or is_ip or not (origin.startswith("https://") or host == "localhost"):
        raise HTTPException(422, "Passkeys brauchen eine feste https-Adresse (Einstellungen → Adresse für QR-Codes und Passkeys)")
    if here and here != origin:
        raise HTTPException(422, f"Passkeys gehen nur unter {origin}")
    return origin


def _rp_id(origin: str) -> str:
    return auth.urlsplit(origin).hostname or ""


def _registration(db: Session, origin: str, user: User, username: str, display_name: str, purpose: str) -> PasskeyOptions:
    options = webauthn.generate_registration_options(
        rp_id=_rp_id(origin), rp_name="WaidLabel", user_id=user.id.encode(), user_name=username,
        user_display_name=display_name,
        # Gerät prüft den Benutzer (PIN/Biometrie): damit sind es zwei Faktoren; residentKey: Anmelden ohne Benutzername
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED, user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in user.passkeys],
    )
    return PasskeyOptions(
        challenge=auth.challenges.add(purpose, (options.challenge, origin)), options=json.loads(webauthn.options_to_json(options)),
    )


def _register(db: Session, user: User, body: NewPasskey, purpose: str) -> str:
    """Prüft die Antwort und legt den Passkey an; liefert die Adresse"""
    pending = auth.challenges.take(body.challenge, purpose)
    if pending is None:
        raise HTTPException(422, "Die Anfrage ist abgelaufen, bitte noch einmal versuchen")
    challenge, origin = pending
    try:
        done = webauthn.verify_registration_response(
            credential=body.credential, expected_challenge=challenge, expected_origin=origin, expected_rp_id=_rp_id(origin),
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, "Der Passkey konnte nicht angelegt werden") from e
    db.add(Passkey(
        user_id=user.id, credential_id=bytes_to_base64url(done.credential_id), public_key=done.credential_public_key,
        sign_count=done.sign_count, name=body.name,
    ))
    try:
        db.flush()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, "Diesen Passkey gibt es schon") from e
    return origin


def _authentication(origin: str, purpose: str, passkeys: list[Passkey] | None = None) -> PasskeyOptions:
    options = webauthn.generate_authentication_options(
        rp_id=_rp_id(origin), user_verification=UserVerificationRequirement.REQUIRED,
        allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in passkeys or []],
    )
    return PasskeyOptions(
        challenge=auth.challenges.add(purpose, (options.challenge, origin)), options=json.loads(webauthn.options_to_json(options)),
    )


def _authenticate(db: Session, body: PasskeyAnswer, purpose: str) -> User | None:
    """Benutzer zum vorgelegten Passkey, None bei jeder Art von Fehler"""
    pending = auth.challenges.take(body.challenge, purpose)
    cred_id: Any = body.credential.get("id")
    if pending is None or not isinstance(cred_id, str):
        return None
    passkey = db.scalar(select(Passkey).where(Passkey.credential_id == cred_id.rstrip("=")))
    if passkey is None:
        return None
    user = db.get(User, passkey.user_id)
    if user is None or not user.active:
        return None
    challenge, origin = pending
    try:
        done = webauthn.verify_authentication_response(
            credential=body.credential, expected_challenge=challenge, expected_origin=origin, expected_rp_id=_rp_id(origin),
            credential_public_key=passkey.public_key, credential_current_sign_count=passkey.sign_count,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError, KeyError, TypeError):
        return None
    passkey.sign_count, passkey.last_used = done.new_sign_count, auth.now()
    return user


# ------------------------------------------------------------------ Passwort + Code


def _check_password(db: Session, username: str, password: str, code: str) -> tuple[User, str] | None:
    user = db.scalar(select(User).where(User.username == username, User.active.is_(True)))
    login = user.password if user else None
    ok = auth.check_password(login.password_hash if login else None, password)
    if not ok or user is None or login is None:
        return None
    how = auth.check_second_factor(db, login, code)
    return (user, how) if how else None


def _set_password(db: Session, user: User, body: NewPasswordIn, purpose: str) -> list[str]:
    secret = auth.challenges.take(body.challenge, purpose, keep=True)
    if secret is None:
        raise HTTPException(422, "Die Einrichtung ist abgelaufen, bitte noch einmal beginnen")
    step = auth.totp_step(secret, body.code.strip().replace(" ", ""))
    if step is None:
        raise HTTPException(422, "Der Code aus der App stimmt nicht")
    if user.username in body.password.lower():
        raise HTTPException(422, "Das Passwort darf den Benutzernamen nicht enthalten")
    auth.challenges.take(body.challenge, purpose)
    codes = auth.new_recovery_codes()
    db.execute(delete(PasswordLogin).where(PasswordLogin.user_id == user.id))
    db.add(PasswordLogin(
        user_id=user.id, password_hash=auth.hash_password(body.password), totp_secret=secret, totp_last_step=step,
        recovery=auth.recovery_hashes(codes),
    ))
    db.flush()
    return codes


def _totp(username: str, purpose: str) -> TotpOut:
    secret = auth.new_totp_secret()
    return TotpOut(challenge=auth.challenges.add(purpose, secret), secret=secret, uri=auth.totp_uri(secret, username))


# ------------------------------------------------------------------ Anmelden


@router.get("/auth/state", response_model=AuthState)
def state(request: Request, db: Session = Depends(get_db)):
    login = load_login(request.headers, request.url.scheme)
    user = db.get(User, login.user_id) if login else None
    untrusted = None
    if login and login.is_admin and "x-forwarded-for" in request.headers:
        # vertrauten Proxys hat uvicorn schon abgeglichen; sonst steht hier noch die Adresse des Proxys selbst
        if _ip(request) not in [v.strip() for v in request.headers["x-forwarded-for"].split(",")]:
            untrusted = _ip(request)
    return AuthState(
        setup_needed=not auth.has_users(db), origin=auth.app_origin(db), user=_me(user) if user else None,
        untrusted_proxy=untrusted, version=__version__ if user else None,
    )


@router.post("/auth/login", response_model=Me)
def login_password(body: PasswordIn, request: Request, response: Response, db: Session = Depends(get_db)):
    name = body.username.strip().lower()
    _limit(request, name)
    found = _check_password(db, name, body.password, body.code)
    if found is None:
        db.rollback()
        auth.log_failure(_ip(request), name)
        auth.record(db, "login_failed", _ip(request), name=name, detail="Passwort")
        db.commit()
        raise HTTPException(401, WRONG)
    user, how = found
    auth.by_name.clear(name)
    _sign_in(db, request, response, user, "Passwort" if how == "code" else "Wiederherstellungscode")
    db.commit()
    return _me(user)


@router.post("/auth/passkey/options", response_model=PasskeyOptions)
def login_passkey_options(request: Request, db: Session = Depends(get_db)):
    _limit(request)
    return _authentication(_site(db, request), "login")


@router.post("/auth/passkey", response_model=Me)
def login_passkey(body: PasskeyAnswer, request: Request, response: Response, db: Session = Depends(get_db)):
    _limit(request)
    user = _authenticate(db, body, "login")
    if user is None:
        auth.log_failure(_ip(request), "")
        auth.record(db, "login_failed", _ip(request), detail="Passkey")
        db.commit()
        raise HTTPException(401, WRONG_PASSKEY)
    _sign_in(db, request, response, user, "Passkey")
    db.commit()
    return _me(user)


@router.post("/auth/logout", status_code=204)
def logout(response: Response, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    db.execute(delete(LoginSession).where(LoginSession.id == login.session_id))
    db.commit()
    response.delete_cookie(COOKIE_PLAIN, path="/", httponly=True, samesite="lax")
    response.delete_cookie(COOKIE_SECURE, path="/", secure=True, httponly=True, samesite="lax")


# ------------------------------------------------------------------ Einladung / Zurücksetzen


def _link(db: Session, token: str) -> User:
    link = db.get(LoginLink, auth.digest(token))
    user = db.get(User, link.user_id) if link and link.expires > auth.now() else None
    if user is None or not user.active:
        raise HTTPException(404, "Der Link ist abgelaufen oder wurde schon verwendet")
    return user


def _begin_link(db: Session, body: LinkProfile) -> User:
    """Link einlösen: alte Zugangsdaten und Sitzungen verfallen. Alles in einer Transaktion mit dem neuen Zugang."""
    user = _link(db, body.token)
    used = db.execute(delete(LoginLink).where(LoginLink.token_hash == auth.digest(body.token)))
    if used.rowcount != 1:
        raise HTTPException(404, "Der Link ist abgelaufen oder wurde schon verwendet")
    if user.last_login is None:
        taken = db.scalar(select(User.id).where(User.username == body.username, User.id != user.id))
        if taken:
            raise HTTPException(409, f"„{body.username}“ ist schon vergeben")
        user.username = body.username
    user.display_name = body.display_name
    db.execute(delete(PasswordLogin).where(PasswordLogin.user_id == user.id))
    db.execute(delete(Passkey).where(Passkey.user_id == user.id))
    auth.end_sessions(db, user.id)
    db.flush()
    db.expire(user)
    return user


@router.post("/auth/link", response_model=LinkOut)
def link_info(body: LinkIn, request: Request, db: Session = Depends(get_db)):
    _limit(request)
    user = _link(db, body.token)
    return LinkOut(username=user.username, display_name=user.display_name, first=user.last_login is None)


@router.post("/auth/link/totp", response_model=TotpOut)
def link_totp(body: LinkProfile, request: Request, db: Session = Depends(get_db)):
    _limit(request)
    user = _link(db, body.token)
    return _totp(body.username if user.last_login is None else user.username, f"totp:{user.id}")


@router.post("/auth/link/password", response_model=RecoveryOut)
def link_password(body: LinkPassword, request: Request, response: Response, db: Session = Depends(get_db)):
    _limit(request)
    user = _begin_link(db, body)
    codes = _set_password(db, user, body, f"totp:{user.id}")
    _sign_in(db, request, response, user, "Link, Passwort")
    db.commit()
    return RecoveryOut(recovery_codes=codes)


@router.post("/auth/link/passkey/options", response_model=PasskeyOptions)
def link_passkey_options(body: LinkProfile, request: Request, db: Session = Depends(get_db)):
    _limit(request)
    user = _link(db, body.token)
    name = body.username if user.last_login is None else user.username
    return _registration(db, _site(db, request, first=not auth.has_users(db)), user, name, body.display_name, f"register:{user.id}")


@router.post("/auth/link/passkey", response_model=Me)
def link_passkey(body: LinkPasskey, request: Request, response: Response, db: Session = Depends(get_db)):
    _limit(request)
    user = _begin_link(db, body)
    origin = _register(db, user, body, f"register:{user.id}")
    if not auth.app_origin(db):
        # ab jetzt fest, sonst wäre der eben angelegte Passkey nicht verwendbar
        db.merge(Setting(key="public_url", value=origin))
    _sign_in(db, request, response, user, "Link, Passkey")
    db.commit()
    return _me(user)


# ------------------------------------------------------------------ Bestätigen


@router.get("/auth/fresh", status_code=204)
def check_fresh(_: Login = Depends(require_fresh)):
    """Vorab prüfen, ob eine Bestätigung nötig ist (für Downloads, die der Browser selbst abruft)"""


def _confirmed(db: Session, login: Login) -> None:
    db.execute(update(LoginSession).where(LoginSession.id == login.session_id).values(confirmed=auth.now()))
    db.commit()


@router.post("/auth/confirm", status_code=204)
def confirm_password(body: ConfirmIn, request: Request, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    _limit(request, login.username)
    found = _check_password(db, login.username, body.password, body.code)
    if found is None:
        db.rollback()
        auth.log_failure(_ip(request), login.username)
        auth.record(db, "confirm_failed", _ip(request), name=login.username, detail="Passwort")
        db.commit()
        raise HTTPException(422, "Passwort oder Code stimmt nicht")
    auth.by_name.clear(login.username)
    _confirmed(db, login)


@router.post("/auth/confirm/passkey/options", response_model=PasskeyOptions)
def confirm_passkey_options(request: Request, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    return _authentication(_site(db, request), f"confirm:{login.user_id}", _user(db, login.user_id).passkeys)


@router.post("/auth/confirm/passkey", status_code=204)
def confirm_passkey(body: PasskeyAnswer, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    user = _authenticate(db, body, f"confirm:{login.user_id}")
    if user is None or user.id != login.user_id:
        db.rollback()
        raise HTTPException(422, WRONG_PASSKEY)
    _confirmed(db, login)


# ------------------------------------------------------------------ Eigenes Konto


@router.get("/account", response_model=AccountOut)
def account(login: Login = Depends(current_login), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    sessions = db.scalars(select(LoginSession).where(LoginSession.user_id == user.id).order_by(LoginSession.seen.desc())).all()
    return AccountOut(
        user=_me(user), has_password=user.password is not None,
        recovery_left=len(user.password.recovery) if user.password else 0, passkeys=user.passkeys,
        sessions=[
            SessionOut(id=s.id, user_agent=s.user_agent, ip=s.ip, created=s.created, seen=s.seen, current=s.id == login.session_id)
            for s in sessions
        ],
    )


@router.put("/account", response_model=Me)
def update_account(body: ProfileIn, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    user.display_name = body.display_name
    db.commit()
    return _me(user)


@router.post("/account/totp", response_model=TotpOut)
def account_totp(login: Login = Depends(require_fresh)):
    return _totp(login.username, f"totp:{login.user_id}")


@router.put("/account/password", response_model=RecoveryOut)
def account_password(body: NewPasswordIn, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    """Passwort und Code-App (neu) einrichten; andere Geräte werden abgemeldet"""
    _limit(request)
    user = _user(db, login.user_id)
    codes = _set_password(db, user, body, f"totp:{user.id}")
    auth.end_sessions(db, user.id, keep=login.session_id)
    auth.record(db, "password_set", _ip(request), user)
    db.commit()
    return RecoveryOut(recovery_codes=codes)


@router.delete("/account/password", status_code=204)
def delete_password(request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    if not user.passkeys:
        raise HTTPException(409, "Ohne Passkey ist das Passwort der einzige Zugang")
    user.password = None
    auth.record(db, "password_removed", _ip(request), user)
    db.commit()


@router.post("/account/recovery", response_model=RecoveryOut)
def new_recovery(request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    if user.password is None:
        raise HTTPException(409, "Wiederherstellungscodes gibt es nur mit Passwort")
    codes = auth.new_recovery_codes()
    user.password.recovery = auth.recovery_hashes(codes)
    auth.record(db, "recovery_new", _ip(request), user)
    db.commit()
    return RecoveryOut(recovery_codes=codes)


@router.post("/account/passkeys/options", response_model=PasskeyOptions)
def passkey_options(request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    if len(user.passkeys) >= MAX_PASSKEYS:
        raise HTTPException(409, f"Höchstens {MAX_PASSKEYS} Passkeys")
    return _registration(db, _site(db, request), user, user.username, user.display_name, f"register:{user.id}")


@router.post("/account/passkeys", status_code=204)
def add_passkey(body: NewPasskey, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    _register(db, user, body, f"register:{user.id}")
    auth.record(db, "passkey_added", _ip(request), user, detail=body.name)
    db.commit()


@router.delete("/account/passkeys/{passkey_id}", status_code=204)
def delete_passkey(passkey_id: int, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, login.user_id)
    passkey = next((p for p in user.passkeys if p.id == passkey_id), None)
    if passkey is None:
        raise HTTPException(404, "Passkey nicht gefunden")
    if len(user.passkeys) == 1 and user.password is None:
        raise HTTPException(409, "Das ist der einzige Zugang. Bitte vorher einen anderen einrichten.")
    auth.record(db, "passkey_removed", _ip(request), user, detail=passkey.name)
    user.passkeys.remove(passkey)
    db.commit()


@router.delete("/account/sessions/{session_id}", status_code=204)
def end_session(session_id: int, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    db.execute(delete(LoginSession).where(LoginSession.id == session_id, LoginSession.user_id == login.user_id))
    db.commit()


@router.post("/account/sessions/end-others", status_code=204)
def end_other_sessions(login: Login = Depends(current_login), db: Session = Depends(get_db)):
    auth.end_sessions(db, login.user_id, keep=login.session_id)
    db.commit()


# ------------------------------------------------------------------ Benutzerverwaltung


def _user_out(db: Session, user: User) -> UserOut:
    expires = db.scalar(select(LoginLink.expires).where(LoginLink.user_id == user.id, LoginLink.expires > auth.now()))
    return UserOut(
        id=user.id, username=user.username, display_name=user.display_name, role=user.role, active=user.active,
        last_login=user.last_login, has_password=user.password is not None, passkeys=len(user.passkeys), link_expires=expires,
    )


def _new_link(db: Session, user: User) -> NewLink:
    token, expires = auth.create_link(db, user)
    return NewLink(token=token, expires=datetime.fromtimestamp(expires, timezone.utc))


@router.get("/users", response_model=list[UserOut], dependencies=[Depends(require_admin)])
def list_users(db: Session = Depends(get_db)):
    return [_user_out(db, u) for u in db.scalars(select(User).order_by(User.display_name))]


@router.post("/users", response_model=NewUser, status_code=201, dependencies=[Depends(require_admin)])
def create_user(body: UserIn, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise HTTPException(409, f"„{body.username}“ gibt es schon")
    user = auth.create_user(db, body.username, body.display_name, body.role)
    link = _new_link(db, user)
    auth.record(db, "user_created", _ip(request), user, detail=f"von {login.username}")
    db.commit()
    return NewUser(user=_user_out(db, user), link=link)


@router.patch("/users/{user_id}", response_model=UserOut, dependencies=[Depends(require_admin)])
def update_user(user_id: str, body: UserPatch, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, user_id)
    loses_admin = user.role == "admin" and (body.role == "user" or body.active is False)
    if loses_admin and not auth.other_admins(db, user.id):
        raise HTTPException(409, "Es muss mindestens einen aktiven Administrator geben")
    if body.display_name is not None:
        user.display_name = body.display_name
    changes = []
    if body.role is not None and body.role != user.role:
        user.role = body.role
        changes.append("Administrator" if body.role == "admin" else "kein Administrator")
    if body.active is not None and body.active != user.active:
        user.active = body.active
        changes.append("aktiv" if body.active else "gesperrt")
        if not body.active:
            auth.end_sessions(db, user.id)
            db.execute(delete(LoginLink).where(LoginLink.user_id == user.id))
    if changes:
        auth.record(db, "user_changed", _ip(request), user, detail=f"{', '.join(changes)}, von {login.username}")
    db.commit()
    return _user_out(db, user)


@router.post("/users/{user_id}/link", response_model=NewLink, dependencies=[Depends(require_admin)])
def user_link(user_id: str, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    """Zugang neu einrichten lassen; die bisherigen Zugangsdaten gelten, bis der Link verwendet wird"""
    user = _user(db, user_id)
    if not user.active:
        raise HTTPException(409, "Der Benutzer ist gesperrt")
    link = _new_link(db, user)
    auth.record(db, "link_created", _ip(request), user, detail=f"von {login.username}")
    db.commit()
    return link


@router.delete("/users/{user_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_user(user_id: str, request: Request, login: Login = Depends(require_fresh), db: Session = Depends(get_db)):
    user = _user(db, user_id)
    if user.id == login.user_id:
        raise HTTPException(409, "Das eigene Konto lässt sich nicht löschen")
    if count := user_data(db, user.id):
        raise HTTPException(409, f"{user.display_name} hat noch {count} Einträge in Lager oder Strecke. Bitte stattdessen sperren.")
    own = select(Store.id).where(Store.owner_id == user.id)
    db.execute(delete(Location).where(Location.store_id.in_(own)))
    db.execute(delete(Store).where(Store.owner_id == user.id))
    db.execute(delete(PrintJob).where(PrintJob.user_id == user.id))
    auth.record(db, "user_deleted", _ip(request), user, detail=f"von {login.username}")
    db.delete(user)
    db.commit()


@router.get("/users/events", response_model=list[AuthEventOut], dependencies=[Depends(require_admin)])
def list_events(db: Session = Depends(get_db)):
    return db.scalars(select(AuthEvent).order_by(AuthEvent.id.desc()).limit(200)).all()
