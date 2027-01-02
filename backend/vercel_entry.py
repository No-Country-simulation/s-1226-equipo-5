"""FastAPI entrypoint for Vercel Services."""

import os

if not os.environ.get("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL is required for the Vercel backend.")

secret = os.environ.get("SECRET_KEY", "")
if len(secret) < 32 or secret == "changeme-super-secret-key":
    raise RuntimeError("Configure a strong SECRET_KEY for the Vercel backend.")

from app.main import app  # noqa: E402

app.debug = False
