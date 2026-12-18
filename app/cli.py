"""Admin helper:  python -m app.cli create-admin you@example.com "Your Company"

The password is asked for interactively, so it never ends up in shell history.
"""
import asyncio
import getpass
import sys

from sqlalchemy import select

from .database import SessionLocal, create_tables
from .models import User
from .security import hash_password


async def create_admin(email: str, company: str, password: str) -> None:
    await create_tables()
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.email == email.lower()))
        if user:
            user.is_admin = True
            print(f"{email} is now an admin.")
        else:
            session.add(User(email=email.lower(), company_name=company,
                             hashed_password=hash_password(password), is_admin=True))
            print(f"Admin {email} created.")
        await session.commit()


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[1] != "create-admin":
        sys.exit(__doc__)
    password = getpass.getpass("Password (min 8 characters): ")
    if len(password) < 8:
        sys.exit("Password too short.")
    asyncio.run(create_admin(sys.argv[2], sys.argv[3], password))


if __name__ == "__main__":
    main()
