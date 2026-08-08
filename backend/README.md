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