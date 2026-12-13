# One container for the whole web app: builds the React site, then serves it and the API with uvicorn.
# Works as a Hugging Face Space (SDK: Docker). Set LLM_API_KEY as a Space secret to enable generated answers.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd -m -u 1000 user
WORKDIR /app
COPY requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements-api.txt
COPY --chown=user . .
COPY --from=web --chown=user /web/dist ./web/dist
USER user
ENV HOME=/home/user PORT=7860 RA_CHILD=1 PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["sh", "-c", "uvicorn api.server:app --host 0.0.0.0 --port ${PORT}"]
