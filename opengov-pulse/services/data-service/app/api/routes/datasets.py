"""
Open Data API - Dataset listing and export.
"""

import io
import json
from datetime import datetime, timedelta
from typing import Optional, List
from uuid import uuid4

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import cached, get_cache

from app.api.schemas import (
    DatasetMetadata, DatasetListResponse, ExportRequest, ExportResponse,
    DataPreview, DatasetStats, ColumnStats
)

router = APIRouter(prefix="/datasets", tags=["Datasets"])


AVAILABLE_DATASETS = {
    "budgets": DatasetMetadata(
        id="budgets",
        name="Government Budgets",
        description="Annual budget allocations and spending by ministry and sector",
        category="Executive",
        source_table="budgets",
        columns=["id", "fiscal_year", "ministry_code", "ministry_name", "allocated_amount", "spent_amount", "sector", "created_at"],
        update_frequency="Monthly",
    ),
    "spending": DatasetMetadata(
        id="spending",
        name="Spending Records",
        description="Individual government spending transactions",
        category="Executive",
        source_table="spending_records",
        columns=["id", "budget_id", "amount", "description", "vendor_id", "category", "spending_date"],
        update_frequency="Daily",
    ),
    "procurements": DatasetMetadata(
        id="procurements",
        name="Public Procurements",
        description="Government tenders and contract awards",
        category="Executive",
        source_table="procurements",
        columns=["id", "tender_number", "title", "ministry_code", "estimated_value", "contract_value", "status", "bidders_count", "procurement_method", "award_date"],
        update_frequency="Daily",
    ),
    "vendors": DatasetMetadata(
        id="vendors",
        name="Government Vendors",
        description="Registered vendors and contractors",
        category="Executive",
        source_table="vendors",
        columns=["id", "name", "registration_number", "total_contracts", "total_value", "performance_rating"],
        update_frequency="Weekly",
    ),
    "bills": DatasetMetadata(
        id="bills",
        name="Legislative Bills",
        description="Bills introduced in parliament with status tracking",
        category="Legislative",
        source_table="bills",
        columns=["id", "bill_number", "title", "summary", "sponsor_id", "status", "introduced_date", "sector"],
        update_frequency="Daily",
    ),
    "members": DatasetMetadata(
        id="members",
        name="Members of Parliament",
        description="Directory of parliamentarians with attendance and voting records",
        category="Legislative",
        source_table="members_of_parliament",
        columns=["id", "name", "constituency", "party", "chamber", "attendance_rate", "voting_participation_rate", "is_active"],
        update_frequency="Weekly",
    ),
    "votes": DatasetMetadata(
        id="votes",
        name="Parliamentary Votes",
        description="Voting records on bills",
        category="Legislative",
        source_table="votes",
        columns=["id", "bill_id", "member_id", "vote", "vote_date", "session_id"],
        update_frequency="Daily",
    ),
    "courts": DatasetMetadata(
        id="courts",
        name="Court Directory",
        description="Courts with jurisdiction and performance metrics",
        category="Judicial",
        source_table="courts",
        columns=["id", "name", "court_type", "jurisdiction", "location", "judges_count", "avg_disposal_days", "pending_cases"],
        update_frequency="Monthly",
    ),
    "cases": DatasetMetadata(
        id="cases",
        name="Court Cases",
        description="Case filings and status (anonymized)",
        category="Judicial",
        source_table="cases",
        columns=["id", "case_number", "court_id", "case_type", "status", "filing_date", "days_pending"],
        update_frequency="Daily",
    ),
    "grievances_stats": DatasetMetadata(
        id="grievances_stats",
        name="Grievance Statistics",
        description="Aggregated grievance statistics by agency (anonymized)",
        category="Citizen",
        source_table="grievances",
        columns=["agency_code", "category", "status", "count", "avg_resolution_days"],
        update_frequency="Daily",
    ),
    "anomalies": DatasetMetadata(
        id="anomalies",
        name="Detected Anomalies",
        description="AI-detected anomalies in government data",
        category="Analytics",
        source_table="anomaly_alerts",
        columns=["id", "entity_type", "anomaly_type", "severity", "confidence_score", "detection_method", "is_reviewed", "created_at"],
        update_frequency="Hourly",
    ),
}


@router.get("", response_model=DatasetListResponse)
async def list_datasets(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
):
    """List all available datasets."""
    datasets = list(AVAILABLE_DATASETS.values())

    if category:
        datasets = [d for d in datasets if d.category.lower() == category.lower()]

    return DatasetListResponse(
        datasets=datasets,
        total=len(datasets),
    )


@router.get("/{dataset_id}", response_model=DatasetMetadata)
async def get_dataset_metadata(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get metadata for a specific dataset."""
    if dataset_id not in AVAILABLE_DATASETS:
        raise HTTPException(status_code=404, detail="Dataset not found")

    dataset = AVAILABLE_DATASETS[dataset_id]

    try:
        count_result = db.execute(text(f"SELECT COUNT(*) FROM {dataset.source_table}")).scalar()
        dataset.row_count = count_result

        updated_result = db.execute(
            text(f"SELECT MAX(created_at) FROM {dataset.source_table}")
        ).scalar()
        dataset.last_updated = updated_result
    except Exception:
        pass

    return dataset


@router.get("/{dataset_id}/preview", response_model=DataPreview)
async def preview_dataset(
    dataset_id: str,
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a preview of dataset rows."""
    if dataset_id not in AVAILABLE_DATASETS:
        raise HTTPException(status_code=404, detail="Dataset not found")

    dataset = AVAILABLE_DATASETS[dataset_id]

    if dataset_id == "grievances_stats":
        query = """
            SELECT agency_code, category, status, COUNT(*) as count,
                   AVG(EXTRACT(EPOCH FROM (resolved_at - submitted_at))/86400)::numeric(10,2) as avg_resolution_days
            FROM grievances
            WHERE resolved_at IS NOT NULL
            GROUP BY agency_code, category, status
            ORDER BY count DESC
            LIMIT :limit
        """
    else:
        columns = ", ".join(dataset.columns)
        query = f"SELECT {columns} FROM {dataset.source_table} LIMIT :limit"

    result = db.execute(text(query), {"limit": limit}).fetchall()

    if dataset_id == "grievances_stats":
        cols = ["agency_code", "category", "status", "count", "avg_resolution_days"]
    else:
        cols = dataset.columns

    data = [dict(zip(cols, [str(v) if v is not None else None for v in row])) for row in result]

    total = db.execute(text(f"SELECT COUNT(*) FROM {dataset.source_table}")).scalar()

    return DataPreview(
        columns=cols,
        data=data,
        total_rows=total,
        preview_rows=len(data),
    )


@router.get("/{dataset_id}/stats", response_model=DatasetStats)
@cached(prefix="dataset:stats", ttl=3600)
async def get_dataset_stats(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get statistics for a dataset."""
    if dataset_id not in AVAILABLE_DATASETS:
        raise HTTPException(status_code=404, detail="Dataset not found")

    dataset = AVAILABLE_DATASETS[dataset_id]

    row_count = db.execute(text(f"SELECT COUNT(*) FROM {dataset.source_table}")).scalar()

    column_stats = []
    for col in dataset.columns[:10]:
        try:
            null_count = db.execute(
                text(f"SELECT COUNT(*) FROM {dataset.source_table} WHERE {col} IS NULL")
            ).scalar()
            unique_count = db.execute(
                text(f"SELECT COUNT(DISTINCT {col}) FROM {dataset.source_table}")
            ).scalar()

            column_stats.append(ColumnStats(
                column=col,
                data_type="unknown",
                null_count=null_count,
                unique_count=unique_count,
            ))
        except Exception:
            column_stats.append(ColumnStats(
                column=col,
                data_type="unknown",
                null_count=0,
                unique_count=0,
            ))

    return DatasetStats(
        dataset_id=dataset_id,
        row_count=row_count,
        column_count=len(dataset.columns),
        columns=column_stats,
        size_bytes=row_count * len(dataset.columns) * 50,
    )


@router.get("/{dataset_id}/download")
async def download_dataset(
    dataset_id: str,
    format: str = Query("csv", pattern="^(csv|json|parquet)$"),
    limit: Optional[int] = Query(None, ge=1, le=100000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download dataset in specified format."""
    if dataset_id not in AVAILABLE_DATASETS:
        raise HTTPException(status_code=404, detail="Dataset not found")

    dataset = AVAILABLE_DATASETS[dataset_id]

    if dataset_id == "grievances_stats":
        query = """
            SELECT agency_code, category, status, COUNT(*) as count
            FROM grievances
            GROUP BY agency_code, category, status
        """
    else:
        columns = ", ".join(dataset.columns)
        query = f"SELECT {columns} FROM {dataset.source_table}"

    if limit:
        query += f" LIMIT {limit}"

    result = db.execute(text(query)).fetchall()

    if dataset_id == "grievances_stats":
        cols = ["agency_code", "category", "status", "count"]
    else:
        cols = dataset.columns

    df = pd.DataFrame(result, columns=cols)

    if format == "csv":
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={dataset_id}.csv"},
        )

    elif format == "json":
        output = df.to_json(orient="records", date_format="iso")
        return StreamingResponse(
            iter([output]),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename={dataset_id}.json"},
        )

    elif format == "parquet":
        output = io.BytesIO()
        df.to_parquet(output, index=False)
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename={dataset_id}.parquet"},
        )
