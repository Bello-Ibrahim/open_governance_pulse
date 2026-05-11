"""
Cross-domain search API.
"""

from typing import Optional, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User

from app.api.schemas import SearchRequest, SearchResponse, SearchResult

router = APIRouter(prefix="/search", tags=["Search"])


SEARCHABLE_ENTITIES = {
    "budgets": {
        "table": "budgets",
        "search_columns": ["ministry_name", "ministry_code"],
        "title_column": "ministry_name",
        "entity_type": "Budget",
    },
    "procurements": {
        "table": "procurements",
        "search_columns": ["title", "tender_number"],
        "title_column": "title",
        "entity_type": "Procurement",
    },
    "vendors": {
        "table": "vendors",
        "search_columns": ["name", "registration_number"],
        "title_column": "name",
        "entity_type": "Vendor",
    },
    "bills": {
        "table": "bills",
        "search_columns": ["title", "summary", "bill_number"],
        "title_column": "title",
        "entity_type": "Bill",
    },
    "members": {
        "table": "members_of_parliament",
        "search_columns": ["name", "constituency", "party"],
        "title_column": "name",
        "entity_type": "Member of Parliament",
    },
    "courts": {
        "table": "courts",
        "search_columns": ["name", "jurisdiction", "location"],
        "title_column": "name",
        "entity_type": "Court",
    },
    "cases": {
        "table": "cases",
        "search_columns": ["case_number", "title"],
        "title_column": "case_number",
        "entity_type": "Case",
    },
}


@router.get("", response_model=SearchResponse)
async def search_all(
    q: str = Query(..., min_length=2, max_length=500, description="Search query"),
    datasets: Optional[List[str]] = Query(None, description="Limit search to specific datasets"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Search across all datasets."""
    results = []
    search_term = f"%{q.lower()}%"

    entities_to_search = SEARCHABLE_ENTITIES
    if datasets:
        entities_to_search = {k: v for k, v in SEARCHABLE_ENTITIES.items() if k in datasets}

    for dataset_id, config in entities_to_search.items():
        table = config["table"]
        title_col = config["title_column"]
        search_cols = config["search_columns"]
        entity_type = config["entity_type"]

        conditions = " OR ".join([f"LOWER({col}::text) LIKE :search" for col in search_cols])
        query = f"""
            SELECT id, {title_col} as title
            FROM {table}
            WHERE {conditions}
            LIMIT :limit
        """

        try:
            rows = db.execute(
                text(query),
                {"search": search_term, "limit": limit},
            ).fetchall()

            for row in rows:
                results.append(SearchResult(
                    dataset=dataset_id,
                    entity_type=entity_type,
                    entity_id=str(row[0]),
                    title=str(row[1]) if row[1] else "",
                    snippet=f"Found in {entity_type}",
                    relevance_score=1.0,
                ))
        except Exception:
            pass

    results = results[:limit]

    return SearchResponse(
        query=q,
        total_results=len(results),
        results=results,
    )


@router.get("/suggest")
async def search_suggestions(
    q: str = Query(..., min_length=1, max_length=100),
    limit: int = Query(10, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get search suggestions."""
    search_term = f"{q.lower()}%"
    suggestions = []

    quick_search = [
        ("bills", "title", "Bill"),
        ("members_of_parliament", "name", "MP"),
        ("procurements", "title", "Procurement"),
        ("vendors", "name", "Vendor"),
    ]

    for table, column, entity_type in quick_search:
        try:
            query = f"""
                SELECT DISTINCT {column}
                FROM {table}
                WHERE LOWER({column}::text) LIKE :search
                LIMIT :limit
            """
            rows = db.execute(
                text(query),
                {"search": search_term, "limit": 3},
            ).fetchall()

            for row in rows:
                if row[0]:
                    suggestions.append({
                        "text": str(row[0]),
                        "type": entity_type,
                    })
        except Exception:
            pass

    return {"suggestions": suggestions[:limit]}


@router.get("/advanced")
async def advanced_search(
    entity_type: str = Query(..., description="Entity type to search"),
    q: Optional[str] = Query(None, description="Free text search"),
    ministry_code: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Advanced search with filters."""
    if entity_type not in SEARCHABLE_ENTITIES:
        return {"error": "Invalid entity type", "valid_types": list(SEARCHABLE_ENTITIES.keys())}

    config = SEARCHABLE_ENTITIES[entity_type]
    table = config["table"]
    title_col = config["title_column"]

    conditions = ["1=1"]
    params = {"limit": limit}

    if q:
        search_cols = config["search_columns"]
        text_conditions = " OR ".join([f"LOWER({col}::text) LIKE :search" for col in search_cols])
        conditions.append(f"({text_conditions})")
        params["search"] = f"%{q.lower()}%"

    if ministry_code and "ministry_code" in get_table_columns(table, db):
        conditions.append("ministry_code = :ministry_code")
        params["ministry_code"] = ministry_code

    if sector and "sector" in get_table_columns(table, db):
        conditions.append("sector = :sector")
        params["sector"] = sector

    if status and "status" in get_table_columns(table, db):
        conditions.append("status = :status")
        params["status"] = status

    where_clause = " AND ".join(conditions)
    query = f"""
        SELECT id, {title_col} as title
        FROM {table}
        WHERE {where_clause}
        LIMIT :limit
    """

    try:
        rows = db.execute(text(query), params).fetchall()
        results = [
            {
                "id": str(row[0]),
                "title": str(row[1]) if row[1] else "",
            }
            for row in rows
        ]
        return {"total": len(results), "results": results}
    except Exception as e:
        return {"error": str(e), "results": []}


def get_table_columns(table: str, db: Session) -> List[str]:
    """Get list of columns for a table."""
    try:
        result = db.execute(
            text("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = :table
            """),
            {"table": table},
        ).fetchall()
        return [row[0] for row in result]
    except Exception:
        return []
