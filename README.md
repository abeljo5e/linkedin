# Personal LinkedIn MCP Server

A single-user Python MCP server that connects an AI client to your LinkedIn account through LinkedIn's official OAuth 2.0 APIs.

## Features
- Check LinkedIn connection status.
- Read basic profile details using OpenID Connect.
- Publish text-only LinkedIn posts.
- Encrypt access tokens at rest in SQLite.
- OAuth callback, health check, and protected disconnect endpoint.

This project does not scrape LinkedIn, read messages, search members, send connection requests, or automate job applications. Available features depend on LinkedIn approving the required products and scopes for your developer app.

## Requirements
- Python 3.11+
- A LinkedIn Developer app with **Sign In with LinkedIn using OpenID Connect** and **Share on LinkedIn** products enabled.
- A Render account for hosted deployment (the included persistent disk requires a paid Starter service).

## LinkedIn app setup
1. Create an app at https://www.linkedin.com/developers/apps.
2. Request/enable the two products listed above.
3. After deployment, add this redirect URL in the app's Auth settings: `https://YOUR-SERVICE.onrender.com/auth/callback`.
4. Keep the Client ID and Client Secret private.

## Deploy on Render
1. Connect this GitHub repository to Render.
2. Create a **Blueprint** from the repository; Render reads `render.yaml`.
3. Set these environment variables in the Render service dashboard:
   - `APP_BASE_URL`: the service's public HTTPS URL, without a trailing slash.
   - `LINKEDIN_CLIENT_ID`
   - `LINKEDIN_CLIENT_SECRET`
   - `TOKEN_ENCRYPTION_KEY`
   - `MCP_API_KEY`
4. Generate the two secrets locally:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
5. Save the environment variables and redeploy.

The Blueprint mounts a persistent disk at `/data` so the encrypted token database survives service restarts. Do not commit secrets to GitHub.

## Connect LinkedIn
Visit `https://YOUR-SERVICE.onrender.com/auth/linkedin`, sign in, and approve the requested permissions.

## MCP endpoint
- Endpoint: `https://YOUR-SERVICE.onrender.com/mcp`
- Transport: Streamable HTTP
- Authentication: Bearer token using the `MCP_API_KEY` value

Configure the MCP client to send the API key as an Authorization Bearer token. Client support for custom MCP servers and static bearer authentication varies by plan and workspace.

## Available MCP tools
- `linkedin_connection_status`
- `linkedin_get_my_profile`
- `linkedin_create_text_post(text, visibility)`

Publishing creates a real LinkedIn post. Review the text and explicitly authorize publication before calling the tool.

## Local development
```bash
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --reload
```

Health check: `http://localhost:8000/health`.

## Security
- Never share LinkedIn secrets, access tokens, the Fernet key, or the MCP API key in chat or source control.
- Use HTTPS in production.
- This is a single-user server; do not share its endpoint or bearer token.
- Access tokens expire; reconnect through `/auth/linkedin` when required.
