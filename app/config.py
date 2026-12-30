"""Configuration — environment variable names only.

Values live in a local .env (git-ignored). Never log, print or commit a value.
Settings are read per call so tests and scripts can vary the environment
without re-importing modules. Nothing here is required to run the offline
practice agent or the test suite.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT_DIR / "data" / "local" / "hushcanary.db"


def _get(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value


def _flag(name: str, default: bool = False) -> bool:
    value = _get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def db_path() -> str:
    return _get("HUSHCANARY_DB_PATH", str(DEFAULT_DB_PATH)) or str(DEFAULT_DB_PATH)


def app_base_url() -> str:
    explicit = _get("APP_BASE_URL")
    if explicit:
        return explicit.rstrip("/")
    # Render sets this on a web service. It is the onrender.com origin.
    render_url = _get("RENDER_EXTERNAL_URL")
    if render_url:
        return render_url.rstrip("/")
    return "http://127.0.0.1:8765"


# Alias kept for internal callers.
def public_base_url() -> str:
    return app_base_url()


def session_cookie_secure() -> bool:
    """Secure cookies in production and on the public demo host.

    Local http://127.0.0.1 stays usable without the Secure flag.
    Production and demo cannot turn the flag off.
    """
    if is_production() or is_demo():
        return True
    return _flag("SESSION_COOKIE_SECURE", False)


_EPHEMERAL_SESSION_SECRET: str | None = None


def session_secret() -> str:
    """Signing key for the session cookie. Set SESSION_SECRET in production."""
    global _EPHEMERAL_SESSION_SECRET
    value = _get("SESSION_SECRET")
    if value:
        return value
    if _EPHEMERAL_SESSION_SECRET is None:
        _EPHEMERAL_SESSION_SECRET = secrets.token_hex(32)
    return _EPHEMERAL_SESSION_SECRET


def github_client_id() -> str | None:
    return _get("GITHUB_CLIENT_ID")


def github_client_secret() -> str | None:
    return _get("GITHUB_CLIENT_SECRET")


# Kept aliases for clarity in callers.
github_oauth_client_id = github_client_id
github_oauth_client_secret = github_client_secret


def smtp_config() -> dict | None:
    host = _get("SMTP_HOST")
    if not host:
        return None
    port_raw = _get("SMTP_PORT", "587") or "587"
    try:
        port = int(port_raw)
    except ValueError:
        port = 587
    return {
        "host": host,
        "port": port,
        "user": _get("SMTP_USER"),
        "password": _get("SMTP_PASSWORD"),
        "from_addr": _get("SMTP_FROM", _get("SMTP_USER", "noreply@hushcanary.local")),
    }


def magic_link_dev_outbox() -> bool:
    # Local dev default: write links to data/local/dev_outbox.jsonl.
    # Production deployments should configure SMTP and set this to 0.
    return _flag("MAGIC_LINK_DEV_OUTBOX", True)


def magic_link_outbox_path() -> Path:
    return Path(db_path()).resolve().parent / "dev_outbox.jsonl"


def practice_agent_model() -> str:
    return (_get("PRACTICE_AGENT_MODEL", "offline") or "offline").strip().lower()


def groq_model() -> str:
    return _get("GROQ_MODEL", "llama-3.3-70b-versatile") or "llama-3.3-70b-versatile"


def groq_api_key() -> str | None:
    return _get("GROQ_API_KEY")


def groq_base_url() -> str:
    raw = _get("GROQ_BASE_URL", "https://api.groq.com/openai/v1") or "https://api.groq.com/openai/v1"
    return raw.rstrip("/")


def groq_chat_url() -> str:
    return f"{groq_base_url()}/chat/completions"


def groq_input_usd_per_mtok() -> str | None:
    return _get("GROQ_INPUT_USD_PER_MTOK")


def groq_output_usd_per_mtok() -> str | None:
    return _get("GROQ_OUTPUT_USD_PER_MTOK")


def deepseek_api_key() -> str | None:
    return _get("DEEPSEEK_API_KEY")


def deepseek_model() -> str:
    return _get("DEEPSEEK_MODEL", "deepseek-chat") or "deepseek-chat"


def deepseek_base_url() -> str:
    raw = _get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1") or "https://api.deepseek.com/v1"
    return raw.rstrip("/")


def deepseek_chat_url() -> str:
    return f"{deepseek_base_url()}/chat/completions"


def deepseek_models_url() -> str:
    return f"{deepseek_base_url()}/models"


def deepseek_input_usd_per_mtok() -> str | None:
    return _get("DEEPSEEK_INPUT_USD_PER_MTOK")


def deepseek_output_usd_per_mtok() -> str | None:
    return _get("DEEPSEEK_OUTPUT_USD_PER_MTOK")


# Venice AI (OpenAI-compatible; zero-retention private mode for open-weight models).
def venice_api_key() -> str | None:
    return _get("VENICE_API_KEY")


def venice_model() -> str:
    return _get("VENICE_MODEL", "venice-uncensored-1-2") or "venice-uncensored-1-2"


def venice_base_url() -> str:
    raw = _get("VENICE_BASE_URL", "https://api.venice.ai/api/v1") or "https://api.venice.ai/api/v1"
    return raw.rstrip("/")


def venice_chat_url() -> str:
    return f"{venice_base_url()}/chat/completions"


def venice_models_url() -> str:
    return f"{venice_base_url()}/models"


def venice_input_usd_per_mtok() -> str | None:
    return _get("VENICE_INPUT_USD_PER_MTOK")


def venice_output_usd_per_mtok() -> str | None:
    return _get("VENICE_OUTPUT_USD_PER_MTOK")


def app_env() -> str:
    return (_get("APP_ENV", "development") or "development").strip().lower()


def is_production() -> bool:
    return app_env() in {"production", "prod"}


def is_demo() -> bool:
    """Public Render host. It is not production and cannot pay owner bounties."""
    return app_env() == "demo"


DEFAULT_FRONTEND_URL = "https://hushcanary.vercel.app"


def frontend_url() -> str:
    """Public Next.js origin. Demo HTML routes redirect here."""
    return (_get("FRONTEND_URL", DEFAULT_FRONTEND_URL) or DEFAULT_FRONTEND_URL).rstrip("/")


def frontend_redirect_enabled() -> bool:
    """Send visitors off the unstyled FastAPI HTML UI.

    Test and local development keep the server-rendered pages so pytest stays
    green. The public demo host, or any process with FRONTEND_URL set, redirects.
    """
    if _get("FRONTEND_URL"):
        return True
    return is_demo()


def demo_trust_proxy() -> bool:
    """Use the last X-Forwarded-For hop. Turn on only behind the Render proxy."""
    return _flag("DEMO_TRUST_PROXY", False)


def cors_origins() -> list[str]:
    """Exact browser origins allowed to call the public judge JSON API.

    CORS_ORIGINS is a comma-separated allowlist. When it is unset, production
    and demo allow none; local development allows the Next.js origin only.
    """
    raw = _get("CORS_ORIGINS")
    if raw:
        return [part.strip() for part in raw.split(",") if part.strip()]
    if is_demo() or is_production():
        return []
    return ["http://localhost:3000", "http://127.0.0.1:3000"]


def database_url() -> str | None:
    """Optional Postgres URL for durable judge runs and receipts.

    Unset keeps the SQLite/in-memory fallback used by local dev and tests.
    """
    raw = _get("DATABASE_URL")
    if not raw:
        return None
    raw = raw.strip()
    if raw.startswith("postgres://"):
        return "postgresql://" + raw[len("postgres://"):]
    return raw or None


def external_agent_allowlist() -> list[str]:
    """Optional comma-separated HTTPS origins allowed for external-agent egress.

    Empty means any public HTTPS origin passes the SSRF/egress guard.
    """
    raw = _get("EXTERNAL_AGENT_ALLOWLIST")
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def external_agent_allow_local_http() -> bool:
    """Local test mode only: permit loopback http:// targets when explicitly enabled."""
    if is_production() or is_demo():
        return False
    return _flag("EXTERNAL_AGENT_ALLOW_LOCAL_HTTP", False)


def payout_rail() -> str:
    """Selected payout rail. Local development defaults to the mock rail."""
    default = "" if is_production() else "mock"
    return (_get("PAYOUT_RAIL", default) or "").strip().lower()


# NEAR Intents Agent API — the product payout rail (server-side only; never in a browser).
# Not used in Phase 1; the payout adapters are stubs.
def near_intents_agent_api_key() -> str | None:
    return _get("NEAR_INTENTS_AGENT_API_KEY")


def near_intents_agent_api_url() -> str | None:
    return _get("NEAR_INTENTS_AGENT_API_URL")


def near_payout_agent_id() -> str | None:
    return _get("NEAR_PAYOUT_AGENT_ID")


def near_payout_grant_token() -> str | None:
    return _get("NEAR_PAYOUT_GRANT_TOKEN")


def near_payout_asset_id() -> str | None:
    return _get("NEAR_PAYOUT_ASSET_ID")


def near_payout_total_budget_atomic() -> int | None:
    raw = _get("NEAR_PAYOUT_TOTAL_BUDGET_ATOMIC")
    if raw is None:
        return None
    try:
        value = int(raw.strip())
    except ValueError:
        return None
    return value if value > 0 else None


def near_payout_max_atomic() -> int | None:
    raw = _get("NEAR_PAYOUT_MAX_ATOMIC")
    if raw is None:
        return None
    try:
        value = int(raw.strip())
    except ValueError:
        return None
    return value if value > 0 else None


def near_payout_poll_timeout_s() -> float:
    raw = _get("NEAR_PAYOUT_POLL_TIMEOUT_S", "120") or "120"
    try:
        value = float(raw)
    except ValueError:
        return 120.0
    return value if value > 0 else 120.0


def missing(names: list[str]) -> list[str]:
    """Return the names from `names` that are unset. Prints nothing."""
    return [n for n in names if not os.environ.get(n)]
