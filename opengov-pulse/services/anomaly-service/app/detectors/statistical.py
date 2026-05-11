"""
Statistical anomaly detection using machine learning.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler


@dataclass
class AnomalyResult:
    entity_id: str
    entity_type: str
    anomaly_type: str
    confidence_score: float
    severity: str
    features: Dict[str, Any]
    detection_method: str


class StatisticalDetector:
    """
    Statistical anomaly detection using IsolationForest and LOF.
    """

    def __init__(self):
        self.isolation_forest = IsolationForest(
            n_estimators=100,
            contamination=0.1,
            random_state=42,
        )
        self.lof = LocalOutlierFactor(
            n_neighbors=20,
            contamination=0.1,
            novelty=True,
        )
        self.scaler = StandardScaler()
        self._is_fitted = False

    def fit(self, data: np.ndarray) -> None:
        """Fit the models on training data."""
        if len(data) < 10:
            return

        scaled_data = self.scaler.fit_transform(data)
        self.isolation_forest.fit(scaled_data)
        self.lof.fit(scaled_data)
        self._is_fitted = True

    def detect(self, data: np.ndarray, entity_ids: List[str], entity_type: str) -> List[AnomalyResult]:
        """Detect anomalies in the data."""
        if not self._is_fitted or len(data) < 1:
            return []

        scaled_data = self.scaler.transform(data)

        if_scores = self.isolation_forest.decision_function(scaled_data)
        if_predictions = self.isolation_forest.predict(scaled_data)

        lof_scores = self.lof.decision_function(scaled_data)
        lof_predictions = self.lof.predict(scaled_data)

        anomalies = []
        for i, (if_pred, lof_pred, if_score, lof_score) in enumerate(
            zip(if_predictions, lof_predictions, if_scores, lof_scores)
        ):
            if if_pred == -1 or lof_pred == -1:
                combined_score = abs(min(if_score, lof_score))
                confidence = min(combined_score / 2, 1.0)
                severity = self._score_to_severity(confidence)

                anomalies.append(AnomalyResult(
                    entity_id=entity_ids[i],
                    entity_type=entity_type,
                    anomaly_type="STATISTICAL_OUTLIER",
                    confidence_score=confidence,
                    severity=severity,
                    features={
                        "isolation_forest_score": float(if_score),
                        "lof_score": float(lof_score),
                        "row_index": i,
                    },
                    detection_method="STATISTICAL",
                ))

        return anomalies

    @staticmethod
    def _score_to_severity(confidence: float) -> str:
        if confidence >= 0.9:
            return "CRITICAL"
        elif confidence >= 0.7:
            return "HIGH"
        elif confidence >= 0.5:
            return "MEDIUM"
        return "LOW"


class ProcurementAnomalyDetector(StatisticalDetector):
    """Specialized detector for procurement anomalies."""

    def prepare_features(self, procurements: List[Dict]) -> tuple:
        """Extract features from procurement data."""
        features = []
        entity_ids = []

        for p in procurements:
            estimated = p.get("estimated_value", 0) or 0
            contract = p.get("contract_value", 0) or 0
            bidders = p.get("bidders_count", 0) or 0

            if estimated > 0 and contract > 0:
                variance_ratio = contract / estimated
            else:
                variance_ratio = 1.0

            features.append([
                contract,
                variance_ratio,
                bidders,
                1 if p.get("procurement_method") == "SINGLE_SOURCE" else 0,
            ])
            entity_ids.append(str(p.get("id")))

        return np.array(features), entity_ids

    def detect_procurement_anomalies(self, procurements: List[Dict]) -> List[AnomalyResult]:
        """Detect anomalies in procurement data."""
        if len(procurements) < 10:
            return []

        features, entity_ids = self.prepare_features(procurements)
        self.fit(features)
        return self.detect(features, entity_ids, "PROCUREMENT")


class SpendingAnomalyDetector(StatisticalDetector):
    """Specialized detector for spending anomalies."""

    def prepare_features(self, spending_records: List[Dict]) -> tuple:
        """Extract features from spending data."""
        features = []
        entity_ids = []

        for s in spending_records:
            features.append([
                float(s.get("amount", 0)),
            ])
            entity_ids.append(str(s.get("id")))

        return np.array(features), entity_ids

    def detect_spending_anomalies(self, spending_records: List[Dict]) -> List[AnomalyResult]:
        """Detect anomalies in spending data."""
        if len(spending_records) < 10:
            return []

        features, entity_ids = self.prepare_features(spending_records)
        self.fit(features)
        return self.detect(features, entity_ids, "SPENDING")


class VendorAnomalyDetector(StatisticalDetector):
    """Specialized detector for vendor anomalies."""

    def prepare_features(self, vendors: List[Dict]) -> tuple:
        """Extract features from vendor data."""
        features = []
        entity_ids = []

        for v in vendors:
            features.append([
                v.get("total_contracts", 0),
                float(v.get("total_value", 0)),
                float(v.get("performance_rating", 3.0) or 3.0),
            ])
            entity_ids.append(str(v.get("id")))

        return np.array(features), entity_ids

    def detect_vendor_anomalies(self, vendors: List[Dict]) -> List[AnomalyResult]:
        """Detect anomalies in vendor data."""
        if len(vendors) < 10:
            return []

        features, entity_ids = self.prepare_features(vendors)
        self.fit(features)
        return self.detect(features, entity_ids, "VENDOR")
