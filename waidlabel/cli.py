import argparse
import sys
from pathlib import Path

from .config import get_settings


def upgrade(url: str | None = None) -> None:
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parent
    cfg = Config()
    cfg.set_main_option("script_location", str(root / "migrations"))
    cfg.set_main_option("sqlalchemy.url", (url or get_settings().db_url).replace("%", "%%"))
    get_settings().data_dir.mkdir(parents=True, exist_ok=True)
    command.upgrade(cfg, "head")


def run_seed() -> None:
    from .db import session_scope
    from .seed import seed

    with session_scope() as db:
        added = seed(db)
    print("Startdaten:", ", ".join(f"{k}={v}" for k, v in added.items()) or "nichts zu tun")


def login_link(username: str | None, only_first: bool) -> int:
    """Link zum Einrichten eines Zugangs: erster Administrator oder Notfall"""
    from sqlalchemy import select

    from . import auth
    from .db import session_scope
    from .models import User

    with session_scope() as db:
        if auth.has_users(db):
            if only_first:
                return 0
            if username is None:
                print("Bitte mit --user NAME. Vorhanden:", ", ".join(db.scalars(select(User.username).order_by(User.username))))
                return 1
            user = db.scalar(select(User).where(User.username == username.lower()))
            if user is None:
                print(f"Benutzer {username} gibt es nicht")
                return 1
            user.active = True
        else:
            # noch niemand angemeldet: der Benutzername lässt sich auf der Seite ändern
            user = db.scalar(select(User).where(User.role == "admin").limit(1))
            user = user or auth.create_user(db, "admin", "Administrator", "admin")
        token, _ = auth.create_link(db, user)
        auth.record(db, "link_created", user=user, detail="Kommandozeile")
        db.commit()
        origin = auth.app_origin(db)
    print("Link zum Einrichten des Zugangs (7 Tage gültig, einmal verwendbar):")
    print(f"  {origin or 'https://<Adresse von WaidLabel>'}/#/einladung/{token}")
    return 0


def set_url(url: str) -> int:
    """Adresse der Installation eintragen; Passkeys, QR-Codes und Einladungen hängen an ihr"""
    from . import auth
    from .db import session_scope
    from .models import Setting

    origin = auth.origin_of(url)
    if not origin.startswith("https://"):
        print(f"Keine https-Adresse: {url}")
        return 1
    with session_scope() as db:
        db.merge(Setting(key="public_url", value=origin))
        db.commit()
    print("Adresse:", origin)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="waidlabel", description="WaidLabel – Etiketten für Wild")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("serve", help="Webserver starten")
    sp.add_argument("--host")
    sp.add_argument("--port", type=int)
    sp.add_argument("--reload", action="store_true")
    sub.add_parser("migrate", help="Datenbank auf den neuesten Stand bringen")
    sub.add_parser("seed", help="Startdaten in leere Bereiche schreiben")
    sub.add_parser("init", help="migrate + seed")
    sub.add_parser("backup", help="Sicherung anlegen und alte löschen")
    rp = sub.add_parser("restore", help="Sicherung zurückspielen (Dienst vorher stoppen)")
    rp.add_argument("file", type=Path)
    lp = sub.add_parser("login-link", help="Link für den ersten Administrator oder bei verlorenem Zugang")
    lp.add_argument("--user", help="Benutzername (nicht nötig, solange es noch keinen Zugang gibt)")
    lp.add_argument("--first", action="store_true", help="nichts tun, wenn es schon einen Zugang gibt")
    up = sub.add_parser("set-url", help="feste Adresse eintragen, z. B. https://label.example.com")
    up.add_argument("url")
    args = p.parse_args(argv)

    if args.cmd == "serve":
        import uvicorn

        s = get_settings()
        uvicorn.run(
            "waidlabel.web.app:app", host=args.host or s.host, port=args.port or s.port,
            reload=args.reload, proxy_headers=True, forwarded_allow_ips=s.trusted_proxies, server_header=False,
        )
    elif args.cmd == "migrate":
        upgrade()
    elif args.cmd == "seed":
        run_seed()
    elif args.cmd == "init":
        upgrade()
        run_seed()
    elif args.cmd == "backup":
        from .backup import prune, run_backup

        print("Sicherung:", run_backup())
        for f in prune():
            print("gelöscht:", f)
        from . import auth, photos
        from .db import session_scope

        with session_scope() as db:
            removed = photos.prune(db)
            auth.prune(db)
        if removed:
            print(f"gelöschte Fotos entfernt: {len(removed)} Dateien")
    elif args.cmd == "restore":
        from .backup import restore

        restore(args.file)
        # die Sicherung kann von einer älteren Version stammen
        upgrade()
        print("zurückgespielt:", args.file)
    elif args.cmd == "login-link":
        return login_link(args.user, args.first)
    elif args.cmd == "set-url":
        return set_url(args.url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
