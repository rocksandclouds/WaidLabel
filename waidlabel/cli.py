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
    args = p.parse_args(argv)

    if args.cmd == "serve":
        import uvicorn

        s = get_settings()
        uvicorn.run(
            "waidlabel.web.app:app", host=args.host or s.host, port=args.port or s.port,
            reload=args.reload, proxy_headers=True, forwarded_allow_ips="*",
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
        from . import photos
        from .db import session_scope

        with session_scope() as db:
            removed = photos.prune(db)
        if removed:
            print(f"gelöschte Fotos entfernt: {len(removed)} Dateien")
    elif args.cmd == "restore":
        from .backup import restore

        restore(args.file)
        print("zurückgespielt:", args.file)
    return 0


if __name__ == "__main__":
    sys.exit(main())
