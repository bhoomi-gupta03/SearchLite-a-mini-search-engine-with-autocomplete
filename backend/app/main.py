import os
import re
import time
from contextlib import asynccontextmanager
from typing import List

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import models, schemas
from .database import Base, SessionLocal, engine as db_engine, get_db
from .engine import BACKEND, SearchEngine
from .seed import SAMPLE_DOCS

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "dev-admin-token")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

search_engine = SearchEngine(256)


def build_index():
    """Create tables, seed an empty DB, and load every document into the C++ index."""
    Base.metadata.create_all(bind=db_engine)
    db = SessionLocal()
    try:
        if db.query(models.Document).count() == 0:
            db.add_all(models.Document(title=t, body=b) for t, b in SAMPLE_DOCS)
            db.commit()
        for d in db.query(models.Document).all():
            search_engine.add_document(d.id, d.title, d.body)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    build_index()
    yield


app = FastAPI(title="SearchLite API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def require_admin(x_admin_token: str = Header(default="")):
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Token")


def make_snippet(body: str, query: str, width: int = 180) -> str:
    terms = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if t]
    lower = body.lower()
    pos = min((lower.find(t) for t in terms if lower.find(t) >= 0), default=0)
    start = max(0, pos - 40)
    snippet = body[start:start + width].strip()
    return ("…" if start > 0 else "") + snippet + ("…" if start + width < len(body) else "")


@app.get("/health")
def health():
    return {"status": "ok", "engine": BACKEND, "documents": search_engine.doc_count()}


@app.get("/search", response_model=schemas.SearchResponse)
def search(q: str = Query(min_length=1, max_length=200), page: int = Query(1, ge=1),
           page_size: int = Query(5, ge=1, le=20), db: Session = Depends(get_db)):
    t0 = time.perf_counter()
    hits = search_engine.search(q, page * page_size + 50)  # a little extra to report a total
    took = (time.perf_counter() - t0) * 1000
    window = hits[(page - 1) * page_size: page * page_size]
    docs = {d.id: d for d in db.query(models.Document).filter(models.Document.id.in_([h[0] for h in window])).all()}
    results = [
        schemas.SearchResult(id=i, title=docs[i].title, snippet=make_snippet(docs[i].body, q), score=round(s, 4))
        for i, s in window if i in docs
    ]
    db.add(models.SearchHistory(query=q.strip().lower(), result_count=len(hits)))
    db.commit()
    return schemas.SearchResponse(query=q, total=len(hits), page=page, page_size=page_size,
                                  took_ms=round(took, 3), engine=BACKEND, results=results)


@app.get("/suggest", response_model=List[schemas.Suggestion])
def suggest(prefix: str = Query(min_length=1, max_length=50), k: int = Query(6, ge=1, le=20)):
    return [schemas.Suggestion(term=t, count=c) for t, c in search_engine.suggest(prefix, k)]


@app.get("/documents", response_model=List[schemas.DocumentOut])
def list_documents(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return db.query(models.Document).order_by(models.Document.id.desc()).limit(limit).all()


@app.post("/documents", response_model=schemas.DocumentOut, status_code=201, dependencies=[Depends(require_admin)])
def create_document(payload: schemas.DocumentIn, db: Session = Depends(get_db)):
    doc = models.Document(title=payload.title, body=payload.body)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    search_engine.add_document(doc.id, doc.title, doc.body)  # incremental index update
    return doc


@app.delete("/documents/{doc_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(models.Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()
    search_engine.remove_document(doc_id)


@app.get("/history", response_model=List[schemas.HistoryItem])
def history(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return db.query(models.SearchHistory).order_by(models.SearchHistory.id.desc()).limit(limit).all()


POPULAR_SQL = text("""
    SELECT day, query, cnt, rnk FROM (
        SELECT date(created_at) AS day, query, COUNT(*) AS cnt,
               RANK() OVER (PARTITION BY date(created_at) ORDER BY COUNT(*) DESC) AS rnk
        FROM search_history
        GROUP BY date(created_at), query
    ) ranked
    WHERE rnk <= :top
    ORDER BY day DESC, rnk, query
""")


@app.get("/popular", response_model=List[schemas.PopularItem])
def popular(top: int = Query(5, ge=1, le=20), db: Session = Depends(get_db)):
    """Top searches per day using GROUP BY + a RANK() window function."""
    rows = db.execute(POPULAR_SQL, {"top": top}).all()
    return [schemas.PopularItem(day=str(r.day), query=r.query, count=r.cnt, rank=r.rnk) for r in rows]
