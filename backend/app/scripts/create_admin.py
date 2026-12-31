from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models.user import User, UserRole, ApprovalStatus
from app.core.security import hash_password


def main():
    print("\n===== HireSense Admin Account Creation =====\n")

    full_name = input("Enter admin full name: ").strip()

    if len(full_name) < 2 or len(full_name) > 100:
        raise SystemExit("Name must contain between 2 and 100 characters.")

    email = input("Enter admin email: ").strip().lower()

    try:
        email = str(TypeAdapter(EmailStr).validate_python(email))
    except ValidationError:
        raise SystemExit("Please enter a valid email address.")

    password = getpass("Enter admin password: ")
    confirm_password = getpass("Confirm admin password: ")

    if password != confirm_password:
        raise SystemExit("Passwords do not match.")

    if len(password) < 8 or len(password) > 128:
        raise SystemExit("Password must contain 8 to 128 characters.")

    db = SessionLocal()

    try:
        existing_user = db.query(User).filter(
            User.email == email
        ).first()

        if existing_user:
            raise SystemExit(
                "An account with this email already exists. "
                "No account was changed."
            )

        admin = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role=UserRole.ADMIN,
            approval_status=ApprovalStatus.APPROVED.value
        )

        db.add(admin)
        db.commit()
        db.refresh(admin)

        print("\nAdmin account created successfully!")
        print("Admin ID:", admin.id)
        print("Admin email:", admin.email)
        print("Role:", admin.role.value)
        print("Approval status:", admin.approval_status)

    except IntegrityError:
        db.rollback()
        raise SystemExit(
            "An account with this email may already exist."
        )
    except SystemExit:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
