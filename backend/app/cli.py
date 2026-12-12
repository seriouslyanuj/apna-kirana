import argparse
from datetime import datetime
from time import sleep

from sqlalchemy import select, update

from app.db.models import User, UserSession
from app.db.session import SessionLocal
from app.seed import seed_categories, seed_demo_products


def main() -> None:
    parser = argparse.ArgumentParser(prog="apna-kirana")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-categories")
    commands.add_parser("seed-demo")
    mail = commands.add_parser("send-notifications")
    mail.add_argument("--watch", action="store_true")
    admin = commands.add_parser("create-admin")
    admin.add_argument("email")
    admin.add_argument("--name", default="Store Owner")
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
            email = args.email.strip().lower()
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(email=email, full_name=args.name, role="admin", is_active=True)
                db.add(user)
            elif user.role != "admin" or not user.is_active:
                user.role = "admin"
                user.is_active = True
                db.flush()
                db.execute(
                    update(UserSession)
                    .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
                    .values(revoked_at=datetime.utcnow())
                )
            db.commit()
            print(f"Admin role provisioned for {email}. Use a verified identity provider to sign in.")


if __name__ == "__main__":
    main()
