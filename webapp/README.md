# CDM Server

Backend web application for [CDM](../README.md) (Centralized Download Manager): FastAPI service, React frontend, and Celery worker for the wishlist feature.

## How it works

This is a centralized solution where multiple clients can connect to the server, send their download status, and receive torrent files for downloading.

```mermaid
graph TD
	A[cdm-client] -->|HTTP| D[cdm-server]
	B[cdm-client] -->|HTTP| D
	C[cdm-client] -->|HTTP| D
```

The client connects to the [Transmission](https://transmissionbt.com/) or [QBitTorrent](https://www.qbittorrent.org/) BitTorrent client to retrieve download information and manage downloads. It then communicates with the server to receive the downloadable torrent file and send the download status.

```mermaid
graph TD
	subgraph "Client machine"
		A[torrent client]
		B[cdm-client]
		A <--> B
	end

	subgraph "Server machine"
		C[cdm-server]
		D[database]
		C <--> D
	end

	E((Internet))

	B --> E
	E --> C
```

The client transmits download status data periodically, allowing the user to check the status in the browser.

```mermaid
sequenceDiagram
	actor user
	participant cdm-server
	participant cdm-client
	participant torrent client

	cdm-client->>torrent client: get all torrent statuses
	activate cdm-client
	activate torrent client
	torrent client-->>cdm-client: all torrent statuses
	deactivate torrent client
	cdm-client->>cdm-server: send all torrent data
	deactivate cdm-client
	user->>cdm-server: Get download status
	activate cdm-server
	cdm-server-->>user: return torrent status
	deactivate cdm-server
```

When the user clicks on "Download" or selects a target device for downloading, the client can retrieve the chosen torrent file and add it to the torrent client.

```mermaid
sequenceDiagram
	actor user
	participant cdm-server
	participant cdm-client
	participant torrent client

	user->>cdm-server: initiate download a movie
	activate cdm-server
	cdm-server->>cdm-server: Download the selected torrent file from NCore and store it temporary
	cdm-server-->>user: added to download queue
	deactivate cdm-server
	user->>cdm-server: initiate download a series
	activate cdm-client
	activate cdm-server
	cdm-server->>cdm-server: Download the selected torrent file from NCore and store it temporary
	cdm-server-->>user: added to download queue
	deactivate cdm-server
	cdm-client->>cdm-server: check download queue
	activate cdm-client
	activate cdm-server
	cdm-server-->>cdm-client: downloadable file list
	deactivate cdm-server
	cdm-client->>cdm-server: download the movie
	activate cdm-server
	cdm-server-->>cdm-client: torrent file for the movie
	deactivate cdm-server
	cdm-client->>torrent client: add torrent file to downloads
	activate torrent client
	torrent client->>torrent client: Downloading the movie to the disk
	torrent client-->>cdm-client: ok
	deactivate torrent client
	cdm-client->>cdm-server: download the series
	activate cdm-server
	cdm-server-->>cdm-client: torrent file for the series
	deactivate cdm-server
	cdm-client->>torrent client: add torrent file to downloads
	activate torrent client
	torrent client->>torrent client: Downloading the series to the disk
	torrent client-->>cdm-client: ok
	deactivate torrent client
	deactivate cdm-client
```

## Available Features

### Admin
- Add new users (name, email, password) and delete existing ones.
- Grant or revoke admin permission per user.
- Change any user's password.
- View active login sessions grouped by user (client type, created and last used time) and revoke any of them.

### Settings
- Users can change their own login password.
- Users can set or delete their own Ncore credentials, which are then used for their downloads instead of the server defaults.
- Users can create named MCP bearer tokens, copy them once, and revoke them individually.

### Devices
- Support for multiple devices.
- Share devices with multiple users across the platform.
- Retrieve a token from a device and link it to a client (one device per client).

### Downloads
- Users can search for torrents on Ncore.
- Download files to multiple devices.
- Users can view the status of their downloads.
- Users can play, pause, or delete their downloads.

### TMDB Search
- Search for movies and series using TMDB.
- Get a downloadable list of movies and series with a single click.

### Wishlist
- Add movies to a wishlist from the TMDB view (bookmark icon on any movie card).
- Select target device and preferred NCore quality (e.g. `HD_HUN`).
- Download attempt starts immediately in the background via Celery worker.
- If the movie is not yet on NCore, it stays in the wishlist and is retried automatically every week (Monday 03:00 UTC).
- On success the wishlist row is deleted and an HTML email is sent to the user.
- View and manage pending wishlist items in the **Wishlist** tab on the TMDB page.

## Installation and configuration
Pull the container:
``` bash
docker pull ghcr.io/radaron/cdmserver:latest
```
Example docker compose file:
``` yaml
services:
  mysql:
    image: mysql:8.0
    container_name: mysql
    environment:
      MYSQL_ROOT_PASSWORD: rootpassword
      MYSQL_DATABASE: mydatabase
      MYSQL_USER: myuser
      MYSQL_PASSWORD: mypassword
    healthcheck:
      test:
        - CMD-SHELL
        - >-
          MYSQL_PWD="$${MYSQL_PASSWORD}" mysql --protocol=TCP
          --host=127.0.0.1 --user="$${MYSQL_USER}"
          --database="$${MYSQL_DATABASE}" --execute="SELECT 1" >/dev/null
      interval: 5s
      timeout: 5s
      start_period: 30s
      retries: 30
    ports:
      - "3306:3306"
  redis:
    image: redis:latest
    container_name: redis
    ports:
      - "6379:6379"
  cdm-server:
    image: ghcr.io/radaron/cdmserver:latest
    container_name: cdm
    ports:
      - "8000:8000"
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    environment:
      ADMIN_EMAIL: admin@admin.hu
      ADMIN_PASSWORD: admin
      DB_HOST: mysql
      DB_NAME: mydatabase
      DB_PASSWORD: mypassword
      DB_PORT: 3306
      DB_USER: myuser
      REDIS_HOST: redis
      REDIS_PORT: 6379
      NCORE_USERNAME: user
      NCORE_PASSWORD: password
      TMDB_API_KEY: your_tmdb_key
      SECRET_KEY: YTzqIUYPqWRewhar1veWth0WRH8d6MMpqP5BQp_pEB8=
      ALLOWED_ORIGINS: https://mydomain.com
```
- The `ADMIN_EMAIL` and `ADMIN_PASSWORD` is the default admin credentials
- `DB_` variables should be the mysql database related variables
- `NCORE_USERNAME` and `NCORE_PASSWORD` also need for the searching logic
- `TMDB_API_KEY` - Create your own key [here](https://www.themoviedb.org/settings/api).
- `SECRET_KEY` is need session and credential encryption. It is a 32 url-safe base64-encoded string.
- `LOG_LEVEL` sets the logging level for the webapp, MCP server, and worker. It defaults to `INFO`; supported values are `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `CRITICAL` (case-insensitive).

### Worker

The Celery worker runs these tasks:

- Scans all wishlists every Friday at 03:00 UTC, downloads available items, and emails results to users.
- Scans an individual user's wishlist on request.
- Searches for and downloads individual wishlist items as part of a scan.
- Revokes refresh sessions unused for over 90 days, checked daily at 04:00 UTC.
  Inactivity is based on the last successful token refresh, falling back to the session's creation time.

Run `cdm-worker` alongside `cdm-server` using the same image with a different command:

``` yaml
  cdm-worker:
    image: ghcr.io/radaron/cdmserver:latest
    container_name: cdm-worker
    command: >
      python -m celery -A worker.celery_app worker
      --beat
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    environment:
      # same env vars as cdm-server, plus:
      SMTP_FROM: cdm@example.com
      SMTP_TOKEN: your_smtp_token
      SMTP_HOST: smtp.protonmail.ch
      SMTP_PORT: 587
```

Additional environment variables for the worker (optional — email is silently skipped if not set):

| Variable | Description |
|---|---|
| `SMTP_FROM` | Sender address |
| `SMTP_TOKEN` | SMTP password / app token |
| `SMTP_HOST` | SMTP server hostname (default: `smtp.protonmail.ch`) |
| `SMTP_PORT` | SMTP port (default: `587`) |

## MCP server

The FastMCP server exposes the CLI's application features over Streamable HTTP at
`http://localhost:8001/mcp`. It runs in a separate container using the same backend
image as the webapp and worker. It accesses the database, Redis, nCore, and TMDB
through shared backend services, including their user and device permission checks.

The included Compose configuration starts `cdm-mcp` alongside the webapp. Copy
`.env.example` to `.env`, configure it for your installation, then use
`make docker-compose` from this directory. The webapp creates the token table on
startup; MCP waits for the database and required tables. Deploy matching versions
of the webapp, worker, and MCP image.

MCP depends on MySQL and Redis and does not call the webapp API. Once the schema
and user tokens are provisioned, MCP can start independently of the webapp.
Devices still communicate with the webapp to report status and receive queued
downloads and instructions; wishlist checks also require the worker.

For an existing deployment using published images, add this service:

```yaml
  cdm-mcp:
    image: ghcr.io/radaron/cdmserver:latest
    command: python -m uvicorn service.mcp_server:app --host 0.0.0.0 --port 8001
    ports:
      - "8001:8001"
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    env_file:
      - .env
    volumes:
      - torrent-files:/torrents
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health', timeout=3).close()"]
      interval: 30s
      timeout: 5s
      start_period: 30s
```

Use the **same torrent volume and mount path** as the webapp and worker. Downloads
queued through MCP write `.torrent` files there for the webapp to serve to devices.
MCP needs the `DB_*`, `REDIS_*`, `NCORE_*`, `TMDB_API_KEY`, and `SECRET_KEY` settings.
`SECRET_KEY` must match the webapp to decrypt users' saved nCore credentials.
`TORRENT_DIR` defaults to `/torrents`. MCP does not require `ADMIN_EMAIL`,
`ADMIN_PASSWORD`, SMTP settings, or `ALLOWED_ORIGINS`, and never initializes or resets
an administrator account.

### Connect a client

1. Sign in to CDM and open **Settings → MCP access tokens**.
2. Enter a recognizable name and select **Generate**.
3. Copy the token immediately. Its plaintext is displayed only once.
4. Configure your MCP client with the server URL and the authorization header:

```json
{
  "mcpServers": {
    "cdm": {
      "url": "https://mcp.example.com/mcp",
      "headers": {
        "Authorization": "Bearer <your-token>"
      }
    }
  }
}
```

The example is for clients supporting HTTP URLs and custom headers; their exact
configuration format may vary. Configure your HTTPS reverse proxy to forward
`/mcp` to port `8001`, preserve authorization headers, and support streaming
responses. `/health` is an unauthenticated process health endpoint. Interactive
OAuth login and OAuth discovery are not provided.

Tokens act with their owner's current permissions, including admin operations.
Multiple tokens may be active, and they remain valid until revoked in Settings.
Revocation and user deletion block subsequent tool calls, including calls over an
established connection. An operation already in progress may finish. Tokens are
stored as SHA-256 digests and cannot be retrieved again. Existing browser/CLI login
tokens and device API keys are not accepted as MCP credentials.

### Available tools

| Area | Tools |
|---|---|
| Profile | `whoami`, `update_profile` |
| Users (admin) | `users_list`, `users_add`, `users_delete`, `users_passwd` |
| Devices | `devices_list`, `devices_add`, `devices_delete` |
| Torrents | `search`, `download` |
| Download status | `status_list`, `status_start`, `status_stop`, `status_delete`, `status_clean` |
| TMDB | `tmdb_search`, `tmdb_popular` |
| Wishlist | `wishlist_list`, `wishlist_types`, `wishlist_add`, `wishlist_delete`, `wishlist_start` |

Tools return structured JSON. Status operations default to the first accessible
device if `device_id` is omitted, matching the CLI. Device API tokens are excluded
from MCP results and are available through the webapp and CLI.
Download and control operations are queued for devices; wishlist availability
checks require the Celery worker.
Client bearer-token configuration replaces CLI login/logout, and MCP server
metadata reports the backend version.
