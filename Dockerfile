# Backend (FastAPI) — Oliveira Games
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
# O seed TAC também vai para backend/app/ — o volume ./data:/app/backend/data
# esconde backend/data/ no container, e é de lá que o seed é carregado.
COPY backend/data/tac_seed.csv ./backend/app/tac_seed.csv
WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
