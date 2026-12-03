import sys

from sqlalchemy import select

from app.auth import hash_password
from app.config import settings
from app.database import SessionLocal
from app.models import AuditLog, User


def main():
    email = (settings.bootstrap_admin_email or "").strip().lower()
    name = (settings.bootstrap_admin_name or "").strip()
    password = (settings.bootstrap_admin_password or "").strip()
    if not email or not name or len(password) < 16:
        print("Set BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_NAME, and a unique 16+ character BOOTSTRAP_ADMIN_PASSWORD in the workspace .env file.", file=sys.stderr)
        raise SystemExit(2)
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            existing.name = name
            existing.password_hash = hash_password(password)
            existing.role = "ADMIN"
            existing.active = True
            db.add(AuditLog(actor_id=existing.id, action="BOOTSTRAP_ADMIN_PROMOTED", resource=f"user:{existing.id}", detail="Account promoted from local bootstrap configuration."))
            db.commit()
            print("Existing account for the configured email promoted to administrator.")
            return
        db.add(User(email=email, name=name, password_hash=hash_password(password), role="ADMIN"))
        db.commit()
    print(f"Administrator account created for {email}.")


if __name__ == "__main__":
    main()
