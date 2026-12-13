import os
import time
import secrets
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, JSONResponse, PlainTextResponse
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.routing import Route, Mount
from mcp.server.fastmcp import FastMCP

APP_BASE_URL = os.getenv("APP_BASE_URL", "").rstrip("/")
CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
ENCRYPTION_KEY = os.getenv("TOKEN_ENCRYPTION_KEY", "")
MCP_API_KEY = os.getenv("MCP_API_KEY", "")
SCOPES = os.getenv("LINKEDIN_SCOPES", "openid profile email w_member_social")

AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
POST_URL = "https://api.linkedin.com/v2/ugcPosts"

mcp = FastMCP("Personal LinkedIn")


def _fernet():
    if not ENCRYPTION_KEY:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not configured.")
    return Fernet(ENCRYPTION_KEY.encode())


def _get_access_token():
    record = load_token()
    if not record:
        raise RuntimeError("LinkedIn is not connected. Open /auth/linkedin and authorize first.")
    if record["expires_at"] <= int(time.time()) + 60:
        clear_token()
        raise RuntimeError("LinkedIn access token expired. Reconnect at /auth/linkedin.")
    try:
        return _fernet().decrypt(record["token"].encode()).decode()
    except (InvalidToken, ValueError):
        clear_token()
        raise RuntimeError("Stored token could not be decrypted. Check TOKEN_ENCRYPTION_KEY and reconnect.")


from storage import save_token, load_token, clear_token


@mcp.tool()
def linkedin_connection_status() -> dict:
    """Check whether the LinkedIn account is connected and whether its token is still valid."""
    record = load_token()
    if not record:
        return {"connected": False, "next_step": "Open your server's /auth/linkedin page to connect."}
    valid = record["expires_at"] > int(time.time()) + 60
    return {
        "connected": valid,
        "expires_at_unix": record["expires_at"],
        "next_step": None if valid else "Reconnect at /auth/linkedin.",
    }


@mcp.tool()
async def linkedin_get_my_profile() -> dict:
    """Read the authenticated member's basic LinkedIn profile using OpenID Connect."""
    token = _get_access_token()
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(USERINFO_URL, headers={"Authorization": f"Bearer {token}"})
    if response.status_code >= 400:
        raise RuntimeError(f"LinkedIn profile request failed ({response.status_code}): {response.text[:500]}")
    data = response.json()
    return {
        key: data.get(key)
        for key in ("sub", "name", "given_name", "family_name", "email", "picture", "locale")
        if data.get(key) is not None
    }


@mcp.tool()
async def linkedin_create_text_post(text: str, visibility: str = "PUBLIC") -> dict:
    """Publish a text-only LinkedIn post. This is a real publishing action; confirm the text before calling."""
    if not text.strip():
        raise ValueError("Post text cannot be empty.")
    if len(text) > 3000:
        raise ValueError("Post is too long for this starter connector (maximum 3000 characters).")
    if visibility not in {"PUBLIC", "CONNECTIONS"}:
        raise ValueError("visibility must be PUBLIC or CONNECTIONS.")
    token = _get_access_token()
    async with httpx.AsyncClient(timeout=30) as client:
        profile_response = await client.get(USERINFO_URL, headers={"Authorization": f"Bearer {token}"})
        if profile_response.status_code >= 400:
            raise RuntimeError(
                f"Could not identify LinkedIn member ({profile_response.status_code}): {profile_response.text[:500]}"
            )
        member_id = profile_response.json().get("sub")
        if not member_id:
            raise RuntimeError("LinkedIn did not return the member identifier (sub).")
        payload = {
            "author": f"urn:li:person:{member_id}",
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": text},
                    "shareMediaCategory": "NONE",
                }
            },
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": visibility},
        }
        response = await client.post(
            POST_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "X-Restli-Protocol-Version": "2.0.0",
                "Content-Type": "application/json",
            },
            json=payload,
        )
    if response.status_code >= 400:
        raise RuntimeError(f"LinkedIn post failed ({response.status_code}): {response.text[:1000]}")
    return {
        "published": True,
        "status_code": response.status_code,
        "post_id": response.headers.get("x-restli-id"),
        "message": "LinkedIn accepted the post.",
    }


async def health(request: Request):
    return JSONResponse({"ok": True, "service": "personal-linkedin-mcp", "mcp_endpoint": "/mcp"})


async def auth_start(request: Request):
    if not (CLIENT_ID and APP_BASE_URL):
        return PlainTextResponse("Set LINKEDIN_CLIENT_ID and APP_BASE_URL before connecting.", status_code=503)
    state = secrets.token_urlsafe(32)
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": f"{APP_BASE_URL}/auth/callback",
        "state": state,
        "scope": SCOPES,
    }
    response = RedirectResponse(f"{AUTH_URL}?{urlencode(params)}")
    response.set_cookie(
        "linkedin_oauth_state", state, httponly=True, secure=True, samesite="lax", max_age=600
    )
    return response


async def auth_callback(request: Request):
    error = request.query_params.get("error")
    if error:
        return PlainTextResponse(f"LinkedIn authorization was not completed: {error}", status_code=400)
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    cookie_state = request.cookies.get("linkedin_oauth_state")
    if not code or not state or not cookie_state or not secrets.compare_digest(state, cookie_state):
        return PlainTextResponse("Invalid or expired OAuth state. Start again at /auth/linkedin.", status_code=400)
    if not (CLIENT_ID and CLIENT_SECRET and APP_BASE_URL):
        return PlainTextResponse("OAuth environment variables are missing.", status_code=503)
    async with httpx.AsyncClient(timeout=30) as client:
        token_response = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": f"{APP_BASE_URL}/auth/callback",
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    if token_response.status_code >= 400:
        return PlainTextResponse(
            f"LinkedIn token exchange failed ({token_response.status_code}): {token_response.text[:1000]}",
            status_code=400,
        )
    token_data = token_response.json()
    access_token = token_data.get("access_token")
    expires_in = int(token_data.get("expires_in", 0))
    if not access_token or expires_in <= 0:
        return PlainTextResponse("LinkedIn returned an incomplete token response.", status_code=400)
    try:
        encrypted = _fernet().encrypt(access_token.encode()).decode()
        save_token(encrypted, int(time.time()) + expires_in)
    except Exception as exc:
        return PlainTextResponse(f"Could not securely store the token: {exc}", status_code=500)
    response = PlainTextResponse(
        "LinkedIn connected successfully. You can close this page and use your ChatGPT MCP connector."
    )
    response.delete_cookie("linkedin_oauth_state")
    return response


async def disconnect(request: Request):
    supplied = request.headers.get("authorization", "")
    if not MCP_API_KEY or not secrets.compare_digest(supplied, f"Bearer {MCP_API_KEY}"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    clear_token()
    return JSONResponse({"disconnected": True})


class MCPKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith(("/mcp", "/disconnect")):
            if not MCP_API_KEY:
                return JSONResponse({"error": "Server authentication is not configured."}, status_code=503)
            supplied = request.headers.get("authorization", "")
            if not secrets.compare_digest(supplied, f"Bearer {MCP_API_KEY}"):
                return JSONResponse({"error": "Unauthorized"}, status_code=401)
        return await call_next(request)


mcp_http_app = mcp.streamable_http_app()
app = FastAPI(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/auth/linkedin", auth_start, methods=["GET"]),
        Route("/auth/callback", auth_callback, methods=["GET"]),
        Route("/disconnect", disconnect, methods=["POST"]),
        Mount("/", app=mcp_http_app),
    ],
    middleware=[Middleware(MCPKeyMiddleware)],
)
