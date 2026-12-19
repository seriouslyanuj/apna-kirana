import argparse
from time import sleep

from app.core.staff import bootstrap_admin
from app.db.session import SessionLocal
from app.seed import seed_categories, seed_demo_products


def main() -> None:
    parser = argparse.ArgumentParser(prog="apna-kirana")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-categories")
    commands.add_parser("seed-demo")
    mail = commands.add_parser("send-notifications")
    mail.add_argument("--watch", action="store_true")
    admin = commands.add_parser("bootstrap-admin")
    admin.add_argument("email")
    args = parser.parse_args()

    if args.command == "send-notifications":
        from app.core.config import settings
        from app.core.notifications import deliver_next

        if not settings.email_notifications_enabled or not settings.email_login_available:
            parser.error("Enable email notifications and configure authenticated SMTP over TLS first.")
        while True:
            if not deliver_next():
                if not args.watch:
                    return
                sleep(5)

    with SessionLocal() as db:
        if args.command == "seed-categories":
            seed_categories(db)
            print("Reference categories are seeded.")
        elif args.command == "seed-demo":
            seed_demo_products(db)
            print("Development demo products are seeded.")
        else:
            try:
                bootstrap_admin(db, args.email)
            except ValueError as exc:
                db.rollback()
                parser.error(str(exc))
            print("Admin access granted. Sign in with the verified Google account again.")


if __name__ == "__main__":
    main()
