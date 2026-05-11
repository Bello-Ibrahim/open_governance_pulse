"""
Pydantic schemas for Data Service API.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class DatasetMetadata(BaseModel):
    id: str
    name: str
    description: str
    category: str
    source_table: str
    row_count: Optional[int] = None
    columns: List[str]
    last_updated: Optional[datetime] = None
    update_frequency: str
    license: str = "Open Government License"


class DatasetListResponse(BaseModel):
    datasets: List[DatasetMetadata]
    total: int


class ExportRequest(BaseModel):
    format: str = Field(..., pattern="^(csv|json|parquet)$")
    filters: Optional[Dict[str, Any]] = None
    columns: Optional[List[str]] = None
    limit: Optional[int] = Field(None, ge=1, le=100000)


class ExportResponse(BaseModel):
    dataset_id: str
    format: str
    row_count: int
    file_size: int
    download_url: str
    expires_at: datetime


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    datasets: Optional[List[str]] = None
    limit: int = Field(20, ge=1, le=100)


class SearchResult(BaseModel):
    dataset: str
    entity_type: str
    entity_id: str
    title: str
    snippet: str
    relevance_score: float


class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: List[SearchResult]


class DataPreview(BaseModel):
    columns: List[str]
    data: List[Dict[str, Any]]
    total_rows: int
    preview_rows: int


class ColumnStats(BaseModel):
    column: str
    data_type: str
    null_count: int
    unique_count: int
    min_value: Optional[Any] = None
    max_value: Optional[Any] = None


class DatasetStats(BaseModel):
    dataset_id: str
    row_count: int
    column_count: int
    columns: List[ColumnStats]
    size_bytes: int


class APIKeyRequest(BaseModel):
    name: str = Field(..., max_length=255)
    organization: Optional[str] = Field(None, max_length=255)
    email: str = Field(..., max_length=255)
    use_case: str = Field(..., max_length=1000)


class APIKeyResponse(BaseModel):
    api_key: str
    name: str
    created_at: datetime
    rate_limit: str = "1000 requests/minute"


class UsageStats(BaseModel):
    api_key_id: str
    period: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    datasets_accessed: Dict[str, int]
    data_downloaded_bytes: int
