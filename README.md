# SearchLite

A mini search engine with autocomplete. A **C++ engine** does the DSA-heavy work, **FastAPI** exposes it as a REST API, **PostgreSQL** stores documents and search history, and a **React** UI sits on top.

```
React (Vercel)  ->  FastAPI (Render, Docker)  ->  C++ engine (pybind11)
                          |
                      PostgreSQL
```

## Engine (C++17, header-only)
| Structure | Used for | Complexity |
|---|---|---|
| Trie | prefix autocomplete with frequency counts | insert O(L), suggest O(P + M log K) |
| Inverted index (hash maps) | term -> documents | lookup O(1) average |
| TF-IDF scoring | ranking | O(postings of query terms) |
| Min-heap of size K | top-K results | O(M log K) |
| LRU cache (list + hash map) | repeated queries | get/put O(1) |

Benchmark (`engine/tests/test_engine.cpp`): 20,000 documents, uncached two-term queries: **~0.05 ms/query** on a sandbox VM. Run it yourself to get numbers for your machine.

## REST API
| Method | Path | Description |
|---|---|---|
| GET | `/search?q=&page=&page_size=` | ranked results with snippets |
| GET | `/suggest?prefix=&k=` | trie autocomplete |
| GET | `/documents` | list documents |
| POST | `/documents` | add a document (header `X-Admin-Token`) |
| DELETE | `/documents/{id}` | remove a document (header `X-Admin-Token`) |
| GET | `/history` | recent searches |
| GET | `/popular` | top searches per day (GROUP BY + `RANK()` window function) |
| GET | `/health` | status and which engine is loaded |

Interactive docs at `/docs`.

## Run locally
```bash
# everything with Docker
docker compose up --build            # API on :8000

# frontend
cd frontend && cp .env.example .env && npm install && npm run dev   # :5173
```
Without Docker: `pip install -r backend/requirements.txt && pip install ./engine`, then `cd backend && uvicorn app.main:app --reload` (uses SQLite unless `DATABASE_URL` is set; falls back to a pure-Python engine if the C++ module is not built).

## Tests
```bash
g++ -std=c++17 -O2 -Iengine/include engine/tests/test_engine.cpp -o /tmp/t && /tmp/t
cd backend && pip install -r requirements-dev.txt && python -m pytest
```

## Deploy
- **Backend:** Render Blueprint (`render.yaml`) builds the Docker image, compiles the C++ module, and provisions Postgres. Set `CORS_ORIGINS` to your frontend URL.
- **Frontend:** Vercel, root directory `frontend`, env var `VITE_API_URL=<your Render URL>`.
