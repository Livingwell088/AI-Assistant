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
