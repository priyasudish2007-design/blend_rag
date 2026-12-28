import hashlib, hmac, secrets, re
from database import get_connection, initialize_database

ITERATIONS = 600_000

def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"

def verify_password(password, stored):
    try:
        algorithm, rounds, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256": return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False

def register_user(full_name, email, password):
    initialize_database()
    full_name, email = full_name.strip(), email.strip().lower()
    if not 2 <= len(full_name) <= 80: return False, "Name must be 2–80 characters."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): return False, "Enter a valid email."
    if not 8 <= len(password) <= 128: return False, "Password must be 8–128 characters."
    try:
        with get_connection() as conn:
            cur = conn.execute("INSERT INTO users (full_name,email,password_hash) VALUES (?,?,?)",
                               (full_name,email,hash_password(password)))
            return True, {"id":cur.lastrowid,"full_name":full_name,"email":email}
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc): return False, "This email is already registered."
        raise

def authenticate_user(email, password):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute("SELECT id,full_name,email,password_hash FROM users WHERE email=?",
                           (email.strip().lower(),)).fetchone()
    if row is None or not verify_password(password,row["password_hash"]): return None
    return {"id":row["id"],"full_name":row["full_name"],"email":row["email"]}
