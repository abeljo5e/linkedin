# Personal LinkedIn MCP Server

A small Python MCP server for connecting your own LinkedIn account through LinkedIn OAuth 2.0. It exposes tools to check connection status, read your basic profile, and publish a text post after you explicitly ask it to.

## Features
- OAuth 2.0 authorization with a state cookie
- MCP over Streamable HTTP at `/mcp`
- Bearer-key protection for MCP requests and `/disconnect`
- Encrypted LinkedIn access-token storage in Supabase Postgres
- Health endpoint at `/health`
- Render Free deployment configuration (no persistent disk required)

## Supported LinkedIn permissions
The starter app requests `openid profile email w_member_social`. LinkedIn must approve the corresponding products for your developer app. This does not provide messaging, member search, connection requests, or job-application automation.

## 1. Create the Supabase database
1. Create a free project at https://supabase.com/dashboard.
2. Open **SQL Editor** and run the contents of [`supabase_schema.sql`](supabase_schema.sql).
3. Open **Project Settings → API** (or **API Keys**).
4. Copy the Project URL and the `service_role` secret key. Keep the service-role key private; never put it in GitHub or share it in chat.

## 2. Deploy on Render Free
1. Open https://dashboard.render.com/ and choose **New → Web Service**.
2. Connect `https://github.com/abeljo5e/linkedin` and select the `main` branch.
3. Choose **Python**, plan **Free**.
4. Build command: `pip install -r requirements.txt`
5. Start command: `uvicorn server:app --host 0.0.0.0 --port $PORT`
6. Add the environment variables listed below. `APP_BASE_URL` must be the final Render URL, e.g. `https://your-service.onrender.com`.

Required environment variables:

| Name | Value |
|---|---|
| `APP_BASE_URL` | Your Render service URL, without trailing slash |
| `LINKEDIN_CLIENT_ID` | LinkedIn developer app client ID |
| `LINKEDIN_CLIENT_SECRET` | LinkedIn developer app client secret |
| `TOKEN_ENCRYPTION_KEY` | Fernet key generated with the command below |
| `MCP_API_KEY` | Long random bearer key generated with the command below |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service-role secret key |
| `LINKEDIN_SCOPES` | `openid profile email w_member_social` |

Generate the two application secrets locally with Python:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit secret values to GitHub. Set them in Render's Environment tab.

## 3. Configure LinkedIn OAuth
In your LinkedIn developer app, add this exact authorized redirect URL:

`https://YOUR-SERVICE.onrender.com/auth/callback`

Replace `YOUR-SERVICE` with your actual Render service name. Enable the LinkedIn products required for OpenID Connect and Share on LinkedIn.

## 4. Connect LinkedIn
After deployment and environment setup, open:

`https://YOUR-SERVICE.onrender.com/auth/linkedin`

Complete LinkedIn authorization. Check `https://YOUR-SERVICE.onrender.com/health` for service health.

## MCP connection
MCP endpoint: `https://YOUR-SERVICE.onrender.com/mcp`

Authentication: HTTP Bearer token using the `MCP_API_KEY` value. Add this endpoint to a ChatGPT client/workspace that supports custom remote MCP connections. Availability depends on the ChatGPT plan and workspace settings.

## Available MCP tools
- `linkedin_connection_status`
- `linkedin_get_my_profile`
- `linkedin_create_text_post(text, visibility)` — publishes a real post; confirm the exact content before invoking.

## Free-tier notes
Render Free services may spin down after inactivity and take time to wake. The service's local filesystem is ephemeral, so this project stores its encrypted OAuth token in Supabase instead. Supabase Free projects may pause after a period of inactivity; check the current Supabase plan terms.

## Local development
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --reload
```
Set the same environment variables before starting the server.

## Security
- Keep LinkedIn client secrets, Supabase service-role keys, the Fernet key, and MCP bearer key private.
- The token is encrypted before it is stored in Supabase.
- If `TOKEN_ENCRYPTION_KEY` is lost or changed, the stored token cannot be decrypted; reconnect LinkedIn after restoring the correct key.
