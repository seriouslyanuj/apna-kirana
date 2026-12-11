import argparse

from sqlalchemy import select

from app.db.models import User
from app.db.session import SessionLocal
from app.seed import seed_categories, seed_demo_products


def main() -> None:
    parser = argparse.ArgumentParser(prog="apna-kirana")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-categories")
    commands.add_parser("seed-demo")
    admin = commands.add_parser("create-admin")
    admin.add_argument("email")
    admin.add_argument("--name", default="Store Owner")
    args = parser.parse_args()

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
            else:
                user.role = "admin"
                user.is_active = True
            db.commit()
            print(f"Admin role provisioned for {email}. Use a verified identity provider to sign in.")


if __name__ == "__main__":
    main()
