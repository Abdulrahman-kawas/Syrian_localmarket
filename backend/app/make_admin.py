"""Give an account the administrator's role: ``python -m app.make_admin ADDRESS``.

For the first administrator, or when nobody knows an administrator's password any more. It
makes the account when nobody has this address, and prints a new password, which opens the
admin web. Needs the database, so only whoever runs the server can do it.
"""

from __future__ import annotations

import argparse
import secrets

from pydantic import EmailStr, TypeAdapter
from sqlalchemy.orm import Session

from app.core import security
from app.core.email import email_key
from app.db.session import SessionLocal
from app.models import User
from app.services import accounts
from app.services.audit import audit


def make(db: Session, address: str) -> str:
    """The new password. Everybody signed in to this account is signed out."""
    user = accounts.proven_holder(db, User.email_key, email_key(address))
    if user is None:
        user = accounts.new_with_address(db, address, "المدير", "", "ar")
    password = secrets.token_urlsafe(12)
    user.role, user.suspended_at = "admin", None
    user.password_hash = security.hash_password(password)
    accounts.revoke_sessions(db, user.id)
    audit(db, user, "make_admin", "user", user.id)
    db.commit()
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", help="e-mail address of the administrator")
    address = TypeAdapter(EmailStr).validate_python(parser.parse_args().address)
    with SessionLocal() as db:
        password = make(db, address)
    print(f"{address} is an administrator. Password, shown only now: {password}")


if __name__ == "__main__":
    main()
