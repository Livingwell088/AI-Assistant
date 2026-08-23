# AI-Assistant
uv run uvicorn ming_house_ai.api:app --reload

uv run python -m ming_house_ai.main

uv run python -m tests.test

# Docker Command

Stop Chroma without deleting its data
- docker compose stop

Start it again:
- docker compose start

Restart it:
- docker compose restart

View logs:
- docker compose logs -f chroma

Remove the container but preserve the database volume:
- docker compose down

Delete both the container and all Chroma data:
- docker compose down -v

## Production indexing

The API only reads and queries existing Chroma collections. It does not create
or populate collections during startup.

Run the dedicated indexer only after the corresponding source data changes:

- `uv run ming-house-index menu`
- `uv run ming-house-index information`
- `uv run ming-house-index all`

The indexer replaces the selected collection so removed menu or information
records cannot remain as stale search results. It validates that the number of
stored records matches the number generated from the source data before it
reports success.

Do not run an indexing command as part of normal API startup. Back up the
`ai-assistant_chroma-data` volume before rebuilding a production index.

### Chroma Cloud

Local development defaults to Docker Chroma using `CHROMA_HOST` and
`CHROMA_PORT`. Production uses Chroma Cloud when `CHROMA_API_KEY` is set:

- `CHROMA_API_KEY` — secret backend-only key
- `CHROMA_TENANT` — Chroma Cloud tenant ID
- `CHROMA_DATABASE=ming-house-production`

Keep the deployed API key read-only and scoped to the production database.
The Chroma 1.5.9 client performs an unnecessary admin-only existence check at
construction time. The application bypasses only that preflight; Chroma Cloud
still authorizes every collection lookup and query using the scoped key.
Use a separate read/write credential only while running the explicit indexing
command. Never expose either key to the frontend.

## Production API sessions

The initial production API uses bounded, process-local session storage. Set:

- `SESSION_TTL_MINUTES=60`
- `MAX_SESSIONS=1000`
- `REQUEST_TIMEOUT_SECONDS=30`
- `LOG_LEVEL=INFO`
- `CORS_ORIGINS=https://minghousema.com,https://www.minghousema.com`

Run exactly one API worker while sessions are stored in memory:

- `uv run uvicorn ming_house_ai.api:app --host 0.0.0.0 --port 8001 --workers 1`

Sessions expire after inactivity, the least-recently-used inactive session is
evicted at capacity, and requests for the same session are serialized. A
backend restart intentionally clears all conversations. Use shared session
storage before adding API workers or backend replicas.
