"""Generate ADMIN_PASSWORD_HASH for backend/.env without echoing the password."""

from getpass import getpass

from app.security import hash_admin_password


def main() -> None:
    password = getpass("New admin password (16+ characters recommended): ")
    confirm = getpass("Confirm admin password: ")
    if len(password) < 12:
        raise SystemExit("Use at least 12 characters.")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    print("ADMIN_PASSWORD_HASH=" + hash_admin_password(password))


if __name__ == "__main__":
    main()
