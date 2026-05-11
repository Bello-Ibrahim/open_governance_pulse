"""
Anomaly detection trigger API routes.
"""

from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ogp_common.database import get_db
from ogp_common.auth import get_current_user, User
from ogp_common.cache import invalidate_cache
from ogp_common.events import EventPublisher

from app.models import AnomalyAlert
from app.detectors.statistical import ProcurementAnomalyDetector, SpendingAnomalyDetector
from app.detectors.rules import RuleEngine
from app.detectors.llm_explainer import get_explainer
from app.api.schemas import DetectionRequest, DetectionResult

router = APIRouter(prefix="/detect", tags=["Detection"])
event_publisher = EventPublisher()


async def run_detection(
    request: DetectionRequest,
    db: Session,
):
    """Run anomaly detection and create alerts."""
    results = {
        "total_detected": 0,
        "by_type": {},
        "by_severity": {},
        "alerts_created": 0,
    }

    rule_engine = RuleEngine()
    explainer = get_explainer()

    context = {}

    if request.entity_type in ["PROCUREMENT", "ALL"]:
        query = "SELECT id, tender_number, title, ministry_code, estimated_value, contract_value, bidders_count, procurement_method, winner_vendor_id, status FROM procurements"
        if request.ministry_code:
            query += f" WHERE ministry_code = '{request.ministry_code}'"

        procurements_result = db.execute(text(query)).fetchall()
        procurements = [dict(row._mapping) for row in procurements_result]
        context["procurements"] = procurements

        proc_detector = ProcurementAnomalyDetector()
        statistical_anomalies = proc_detector.detect_procurement_anomalies(procurements)

        for anomaly in statistical_anomalies:
            explanation = ""
            if request.include_explanations:
                explanation = await explainer.explain_anomaly(
                    anomaly.anomaly_type,
                    anomaly.entity_type,
                    anomaly.severity,
                    anomaly.features,
                )

            alert = AnomalyAlert(
                entity_type=anomaly.entity_type,
                entity_id=anomaly.entity_id,
                anomaly_type=anomaly.anomaly_type,
                severity=anomaly.severity,
                confidence_score=anomaly.confidence_score,
                description=f"Statistical anomaly detected in procurement data",
                ai_explanation=explanation,
                detection_method=anomaly.detection_method,
            )
            db.add(alert)
            results["alerts_created"] += 1
            results["total_detected"] += 1
            results["by_type"][anomaly.anomaly_type] = results["by_type"].get(anomaly.anomaly_type, 0) + 1
            results["by_severity"][anomaly.severity] = results["by_severity"].get(anomaly.severity, 0) + 1

    if request.entity_type in ["SPENDING", "ALL"]:
        query = "SELECT id, budget_id, amount, description, vendor_id, category, spending_date FROM spending_records"
        spending_result = db.execute(text(query)).fetchall()
        spending = [dict(row._mapping) for row in spending_result]
        context["spending"] = spending

        spend_detector = SpendingAnomalyDetector()
        statistical_anomalies = spend_detector.detect_spending_anomalies(spending)

        for anomaly in statistical_anomalies:
            explanation = ""
            if request.include_explanations:
                explanation = await explainer.explain_anomaly(
                    anomaly.anomaly_type,
                    anomaly.entity_type,
                    anomaly.severity,
                    anomaly.features,
                )

            alert = AnomalyAlert(
                entity_type=anomaly.entity_type,
                entity_id=anomaly.entity_id,
                anomaly_type=anomaly.anomaly_type,
                severity=anomaly.severity,
                confidence_score=anomaly.confidence_score,
                description=f"Statistical anomaly detected in spending data",
                ai_explanation=explanation,
                detection_method=anomaly.detection_method,
            )
            db.add(alert)
            results["alerts_created"] += 1
            results["total_detected"] += 1
            results["by_type"][anomaly.anomaly_type] = results["by_type"].get(anomaly.anomaly_type, 0) + 1
            results["by_severity"][anomaly.severity] = results["by_severity"].get(anomaly.severity, 0) + 1

    rule_violations = rule_engine.check_all_rules(context)

    for violation in rule_violations:
        existing = db.execute(
            select(AnomalyAlert).where(
                AnomalyAlert.entity_id == violation.entity_id,
                AnomalyAlert.anomaly_type == violation.rule_name,
                AnomalyAlert.is_reviewed == False,
            )
        ).scalar_one_or_none()

        if existing:
            continue

        explanation = ""
        if request.include_explanations:
            explanation = await explainer.explain_anomaly(
                violation.rule_name,
                violation.entity_type,
                violation.severity,
                violation.details,
            )

        alert = AnomalyAlert(
            entity_type=violation.entity_type,
            entity_id=violation.entity_id,
            anomaly_type=violation.rule_name,
            severity=violation.severity,
            confidence_score=0.95,
            description=violation.description,
            ai_explanation=explanation,
            detection_method="RULE_BASED",
        )
        db.add(alert)
        results["alerts_created"] += 1
        results["total_detected"] += 1
        results["by_type"][violation.rule_name] = results["by_type"].get(violation.rule_name, 0) + 1
        results["by_severity"][violation.severity] = results["by_severity"].get(violation.severity, 0) + 1

        event_publisher.publish_anomaly_detected(
            entity_type=violation.entity_type,
            entity_id=violation.entity_id,
            anomaly_type=violation.rule_name,
            severity=violation.severity,
            details=violation.details,
        )

    db.commit()
    invalidate_cache("alerts:*")

    return results


@router.post("", response_model=DetectionResult)
async def trigger_detection(
    request: DetectionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Trigger anomaly detection run."""
    results = await run_detection(request, db)
    return DetectionResult(**results)


@router.post("/quick-scan")
async def quick_scan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run a quick scan for critical anomalies only."""
    request = DetectionRequest(
        entity_type="ALL",
        include_explanations=False,
    )

    results = await run_detection(request, db)

    critical_count = results["by_severity"].get("CRITICAL", 0)
    high_count = results["by_severity"].get("HIGH", 0)

    return {
        "scan_completed": True,
        "critical_alerts": critical_count,
        "high_alerts": high_count,
        "total_new_alerts": results["alerts_created"],
    }
