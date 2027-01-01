"""Anmeldung: Passwörter, Code-App (TOTP), Sitzungen, Einmal-Links, Sperren.

Kurzlebiges (offene Passkey-Anfragen, Fehlversuche) liegt im Arbeitsspeicher; WaidLabel läuft als ein Prozess.
"""

import base64
import hashlib
import hmac
import ipaddress
import logging
import secrets
import struct
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .models import AuthEvent, LoginLink, LoginSession, PasswordLogin, Setting, User

log = logging.getLogger("waidlabel.auth")

DAY = 86400
SESSION_IDLE = 30 * DAY
SESSION_MAX = 180 * DAY
# so lange nach Anmeldung/Bestätigung sind heikle Aktionen ohne erneute Bestätigung erlaubt
CONFIRM_FOR = 15 * 60
LINK_VALID = 7 * DAY
EVENTS_KEEP = 180 * DAY
CHALLENGE_VALID = 10 * 60


def now() -> int:
    return int(time.time())


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> str:
    """Für zufällige Token genügt SHA-256 (nicht für Passwörter)"""
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------------------------------ Passwort

_hasher = PasswordHasher()
# Argon2 braucht 64 MB je Prüfung: begrenzen, damit viele Anfragen den Container nicht überlasten
_hash_slots = threading.Semaphore(2)
_dummy_hash = _hasher.hash(secrets.token_hex(16))


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def check_password(stored: str | None, password: str) -> bool:
    """Ohne Konto wird trotzdem gerechnet, damit die Dauer nicht verrät, ob es den Benutzer gibt"""
    with _hash_slots:
        try:
            _hasher.verify(stored or _dummy_hash, password)
        except (VerificationError, InvalidHashError):
            return False
    return stored is not None


# ------------------------------------------------------------------ Code-App (TOTP, RFC 6238: SHA-1, 6 Stellen, 30 s)


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def totp_code(secret: str, step: int) -> str:
    mac = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), "sha1").digest()
    pos = mac[-1] & 15
    return f"{(struct.unpack('>I', mac[pos:pos + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def totp_step(secret: str, code: str, after: int = 0) -> int | None:
    """Passender Zeitschritt (± 30 s Uhrenabweichung), nur neuere als `after`"""
    current = now() // 30
    for step in (current, current - 1, current + 1):
        if step > after and hmac.compare_digest(totp_code(secret, step).encode(), code.encode()):
            return step
    return None


def totp_uri(secret: str, username: str) -> str:
    return f"otpauth://totp/WaidLabel:{quote(username)}?secret={secret}&issuer=WaidLabel"


RECOVERY_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def new_recovery_codes() -> list[str]:
    def part() -> str:
        return "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(5))

    return [f"{part()}-{part()}" for _ in range(10)]


def _norm(code: str) -> str:
    return "".join(c for c in code.upper() if c.isalnum())


def recovery_hashes(codes: list[str]) -> list[str]:
    return [digest(_norm(c)) for c in codes]


def check_second_factor(db: Session, login: PasswordLogin, code: str) -> str | None:
    """Code der App oder Wiederherstellungscode; beides gilt danach nicht mehr. Liefert die Art.

    Bedingte Updates statt Zuweisung: Kommt derselbe Code gleichzeitig zweimal, gewinnt nur eine Anfrage.
    """
    code, mine = _norm(code), PasswordLogin.user_id == login.user_id
    if len(code) == 6:
        step = totp_step(login.totp_secret, code, login.totp_last_step)
        if step is None:
            return None
        stmt = update(PasswordLogin).where(mine, PasswordLogin.totp_last_step < step).values(totp_last_step=step)
        kind = "code"
    elif digest(code) in login.recovery:
        rest = [h for h in login.recovery if h != digest(code)]
        stmt = update(PasswordLogin).where(mine, PasswordLogin.recovery == login.recovery).values(recovery=rest)
        kind = "recovery"
    else:
        return None
    return kind if db.execute(stmt).rowcount == 1 else None


# ------------------------------------------------------------------ Sperre bei Fehlversuchen


class TooManyAttempts(Exception):
    pass


class Limiter:
    """Höchstens `limit` Versuche je Schlüssel und Zeitfenster; gezählt wird vor der Prüfung"""

    def __init__(self, limit: int, window: int = 15 * 60, max_keys: int = 20_000) -> None:
        self.limit, self.window, self.max_keys = limit, window, max_keys
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def hit(self, key: str) -> None:
        t = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            self._hits.move_to_end(key)
            while hits and hits[0] < t - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                raise TooManyAttempts
            hits.append(t)
            while len(self._hits) > self.max_keys:
                self._hits.popitem(last=False)

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


# je Absender bzw. je Benutzername (Passkeys betrifft die Sperre des Namens nicht)
by_ip = Limiter(40)
by_name = Limiter(20)


def ip_key(ip: str) -> str:
    """IPv6: Anschlüsse haben ein ganzes /64"""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    return str(ipaddress.ip_network((addr, 64), strict=False)) if addr.version == 6 else ip


class Challenges:
    """Offene Anfragen (Passkey, Einrichten der Code-App), jede nur einmal verwendbar"""

    def __init__(self, max_items: int = 5000) -> None:
        self._items: OrderedDict[str, tuple[float, str, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self.max_items = max_items

    def add(self, purpose: str, value: Any) -> str:
        token = new_token()
        with self._lock:
            self._items[token] = (time.monotonic() + CHALLENGE_VALID, purpose, value)
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)
        return token

    def take(self, token: str, purpose: str, keep: bool = False) -> Any:
        with self._lock:
            item = self._items.get(token)
            if item is None or item[1] != purpose:
                return None
            if not keep or item[0] < time.monotonic():
                del self._items[token]
        return item[2] if item[0] >= time.monotonic() else None


challenges = Challenges()


# ------------------------------------------------------------------ Protokoll


def record(db: Session, action: str, ip: str = "", user: User | None = None, name: str = "", detail: str = "") -> None:
    db.add(AuthEvent(
        at=now(), action=action, ip=ip[:64], user_id=user.id if user else None,
        name=(name or (user.username if user else ""))[:100], detail=detail[:200],
    ))


def log_failure(ip: str, name: str) -> None:
    """Für fail2ban & Co.: feste Form, Name ohne Steuerzeichen"""
    log.warning("Anmeldung fehlgeschlagen ip=%s name=%s", ip, ascii(name[:40]))


def prune(db: Session) -> None:
    """Abgelaufenes löschen (täglich mit der Sicherung)"""
    t = now()
    db.execute(delete(AuthEvent).where(AuthEvent.at < t - EVENTS_KEEP))
    db.execute(delete(LoginLink).where(LoginLink.expires < t))
    db.execute(delete(LoginSession).where((LoginSession.seen < t - SESSION_IDLE) | (LoginSession.created < t - SESSION_MAX)))
    db.commit()


# ------------------------------------------------------------------ Sitzungen


@dataclass(frozen=True)
class Login:
    """Wer die aktuelle Anfrage stellt"""

    user_id: str
    username: str
    role: str
    session_id: int
    confirmed: int

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def fresh(self) -> bool:
        return self.confirmed > now() - CONFIRM_FOR


def start_session(db: Session, user: User, ip: str, user_agent: str) -> str:
    token, t = new_token(), now()
    user.last_login = t
    db.add(LoginSession(
        token_hash=digest(token), user_id=user.id, created=t, seen=t, confirmed=t, ip=ip[:64], user_agent=user_agent[:300],
    ))
    return token


def find_session(db: Session, token: str) -> Login | None:
    row = db.execute(
        select(LoginSession, User).join(User, User.id == LoginSession.user_id)
        .where(LoginSession.token_hash == digest(token), User.active.is_(True))
    ).first()
    if row is None:
        return None
    session, user = row
    t = now()
    if session.seen < t - SESSION_IDLE or session.created < t - SESSION_MAX:
        return None
    if session.seen < t - 300:
        session.seen = t
        db.commit()
    return Login(user.id, user.username, user.role, session.id, session.confirmed)


def end_sessions(db: Session, user_id: str, keep: int | None = None) -> None:
    stmt = delete(LoginSession).where(LoginSession.user_id == user_id)
    db.execute(stmt if keep is None else stmt.where(LoginSession.id != keep))


# ------------------------------------------------------------------ Benutzer


def has_users(db: Session) -> bool:
    """Ob sich schon jemand anmelden kann (ein nur eingeladener Administrator zählt nicht)"""
    return db.scalar(select(User.id).where(User.last_login.is_not(None)).limit(1)) is not None


def other_admins(db: Session, user_id: str) -> int:
    """weitere Administratoren, die sich auch anmelden können"""
    return db.scalar(
        select(func.count()).select_from(User)
        .where(User.role == "admin", User.active.is_(True), User.id != user_id, User.last_login.is_not(None))
    ) or 0


def create_user(db: Session, username: str, display_name: str, role: str = "user") -> User:
    user = User(id=secrets.token_hex(16), username=username, display_name=display_name, role=role, active=True)
    db.add(user)
    db.flush()
    return user


def create_link(db: Session, user: User) -> tuple[str, int]:
    """Neuer Link; frühere desselben Benutzers verfallen"""
    token, expires = new_token(), now() + LINK_VALID
    db.execute(delete(LoginLink).where(LoginLink.user_id == user.id))
    db.add(LoginLink(token_hash=digest(token), user_id=user.id, expires=expires))
    return token, expires


def origin_of(url: str) -> str:
    """https://host[:port] einer Adresse, sonst leer"""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower() if parts.scheme and parts.hostname else ""


def app_origin(db: Session) -> str:
    """Feste Adresse der Installation (Einstellung `public_url`); an sie sind Passkeys gebunden"""
    row = db.get(Setting, "public_url")
    return origin_of(row.value) if row is not None and isinstance(row.value, str) else ""
