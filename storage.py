"""Supabase PostgREST storage for the encrypted LinkedIn OAuth token."""
import os
import httpx


def _config():
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        raise RuntimeError(
            "Supabase storage is not configured. Set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY in the Render environment."
        )
    return f"{url}/rest/v1/linkedin_tokens", {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def save_token(token: str, expires_at: int):
    endpoint, headers = _config()
    response = httpx.post(
        endpoint,
        params={"on_conflict": "id"},
        headers={**headers, "Prefer": "resolution=merge-duplicates,return=minimal"},
        json={"id": 1, "token": token, "expires_at": expires_at},
        timeout=20,
    )
    response.raise_for_status()


def load_token():
    endpoint, headers = _config()
    response = httpx.get(
        endpoint,
        params={"select": "token,expires_at", "id": "eq.1", "limit": "1"},
        headers=headers,
        timeout=20,
    )
    response.raise_for_status()
    rows = response.json()
    return rows[0] if rows else None


def clear_token():
    endpoint, headers = _config()
    response = httpx.delete(
        endpoint,
        params={"id": "eq.1"},
        headers={**headers, "Prefer": "return=minimal"},
        timeout=20,
    )
    response.raise_for_status()
