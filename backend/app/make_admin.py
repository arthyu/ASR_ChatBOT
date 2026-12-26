"""Grant admin rights: python -m app.make_admin user@example.com"""
import sys

from sqlalchemy import select

from .db import SessionLocal
from .models import User

if len(sys.argv) != 2:
    sys.exit(__doc__)
with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == sys.argv[1].lower()))
    if not user:
        sys.exit("No user with that email. Register in the app first.")
    user.is_admin = True
    db.commit()
    print(f"{user.email} is now an admin.")
