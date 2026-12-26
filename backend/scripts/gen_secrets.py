"""Print fresh secrets for backend/.env (run: python scripts/gen_secrets.py)."""

import base64
import os
import secrets

print(f"JWT_SECRET={secrets.token_urlsafe(64)}")
print(f"PII_KEY={base64.b64encode(os.urandom(32)).decode()}")
print(f"HMAC_KEY={base64.b64encode(os.urandom(32)).decode()}")
print(f"AUDIT_HMAC_KEY={base64.b64encode(os.urandom(32)).decode()}")
