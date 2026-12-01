"""Provision the reserved owner using a trusted database operator connection."""
import getpass
import hashlib
import os
import secrets
import uuid
from pathlib import Path
import psycopg

root = Path(__file__).resolve().parents[1]
if os.getenv("DATABASE_URL"):
    connection = psycopg.connect(os.environ["DATABASE_URL"])
else:
    port = (root/"data/postmaster.pid").read_text().splitlines()[3]
    connection = psycopg.connect(host="127.0.0.1", port=port, user="postgres", dbname="postgres")
with connection as db:
    row = db.execute("SELECT id FROM accounts WHERE username=%s", ("raj07s",)).fetchone()
    if row:
        if not db.execute("SELECT 1 FROM administrators WHERE account_id=%s",row).fetchone():
            raise SystemExit("Username already registered. Verify ownership before granting this account access.")
    else:
        password = getpass.getpass("Choose the owner password: ")
        if not 10 <= len(password) <= 128 or password != getpass.getpass("Confirm password: "):
            raise SystemExit("Passwords must match and contain 10 to 128 characters.")
        ident = str(uuid.uuid4())
        salt = secrets.token_bytes(16)
        digest = hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1).hex()
        db.execute("INSERT INTO accounts VALUES (%s,%s,%s,%s)",(ident,"raj07s",salt.hex(),digest))
        db.execute("INSERT INTO administrators VALUES (%s)",(ident,))
    print("Owner account is ready.")
