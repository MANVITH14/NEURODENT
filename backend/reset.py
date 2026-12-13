import sys, getpass
from backend.database import Session, User
from argon2 import PasswordHasher

with Session() as db:
    user = db.query(User).filter_by(email=sys.argv[1].lower()).one()
    password = getpass.getpass("New password: ")
    if len(password) < 10 or password != getpass.getpass("Confirm: "):
        raise SystemExit("Passwords must match and contain at least ten characters")
    user.password = PasswordHasher().hash(password)
    user.epoch += 1
    db.commit()
