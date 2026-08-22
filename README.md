Start everything from the repository root

- Chroma
cd backend
docker compose up -d
docker compose ps


- Backend
cd backend
uv sync
uv run uvicorn ming_house_ai.api:app --host 127.0.0.1 --port 8001 --workers 1


- Frontend
cd frontend
npm install
npm run dev


- To Stop (perservating indexed data)
cd backend
docker compose stop

