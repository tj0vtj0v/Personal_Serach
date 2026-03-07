# PersonalSearch

Self-hosted personal file search with natural language queries. Privacy-first: no cloud services.

## Prerequisites

- Python 3.12+ (managed by uv)
- Node.js 20+
- [uv](https://docs.astral.sh/uv/) — install with: `curl -LsSf https://astral.sh/uv/install.sh | sh`

## Setup

### 1. Install Python dependencies

```bash
uv sync
```

### 2. Install frontend dependencies

```bash
cd frontend && npm install && cd ..
```

### 3. Install root dev tools

```bash
npm install
```

## Development

Start both backend and frontend with one command from the repo root:

```bash
npm run dev
```

- Backend: http://localhost:8000
- Frontend: http://localhost:5173
- API health check: http://localhost:8000/api/health

Or start services individually:

```bash
npm run dev:backend    # FastAPI on port 8000
npm run dev:frontend   # SvelteKit on port 5173
```

## Running Tests

```bash
uv run --directory backend pytest tests/ -v
```

## Project Structure

```
PersonalSearch/
├── backend/          # Python FastAPI backend
│   ├── app/          # Application code
│   └── tests/        # pytest test suite
├── frontend/         # SvelteKit frontend
│   └── src/          # Svelte components and routes
├── pyproject.toml    # uv workspace root
└── package.json      # Root dev scripts
```
