from datetime import datetime
from typing import List

from pydantic import BaseModel, Field


class DocumentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)


class DocumentOut(BaseModel):
    id: int
    title: str
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SearchResult(BaseModel):
    id: int
    title: str
    snippet: str
    score: float


class SearchResponse(BaseModel):
    query: str
    total: int
    page: int
    page_size: int
    took_ms: float
    engine: str
    results: List[SearchResult]


class Suggestion(BaseModel):
    term: str
    count: int


class HistoryItem(BaseModel):
    id: int
    query: str
    result_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class PopularItem(BaseModel):
    day: str
    query: str
    count: int
    rank: int
