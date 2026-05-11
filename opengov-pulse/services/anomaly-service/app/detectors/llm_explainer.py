"""
LLM-powered anomaly explanation using Claude API.
"""

import os
from typing import Dict, Any, Optional
import httpx


ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")


class AnomalyExplainer:
    """
    Generate human-readable explanations for detected anomalies using Claude.
    """

    def __init__(self):
        self.api_key = ANTHROPIC_API_KEY
        self.model = ANTHROPIC_MODEL
        self.base_url = "https://api.anthropic.com/v1/messages"

    async def explain_anomaly(
        self,
        anomaly_type: str,
        entity_type: str,
        severity: str,
        details: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate a human-readable explanation for an anomaly."""

        if not self.api_key:
            return self._generate_template_explanation(anomaly_type, entity_type, severity, details)

        prompt = self._build_prompt(anomaly_type, entity_type, severity, details, context)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.base_url,
                    headers={
                        "x-api-key": self.api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "max_tokens": 500,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    timeout=30.0,
                )

                if response.status_code == 200:
                    data = response.json()
                    return data["content"][0]["text"]
                else:
                    return self._generate_template_explanation(anomaly_type, entity_type, severity, details)

        except Exception:
            return self._generate_template_explanation(anomaly_type, entity_type, severity, details)

    def _build_prompt(
        self,
        anomaly_type: str,
        entity_type: str,
        severity: str,
        details: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Build the prompt for Claude."""

        prompt = f"""You are an expert in government financial auditing and transparency.
Analyze this detected anomaly and provide a clear, professional explanation that:
1. Summarizes what was detected
2. Explains why this might be concerning
3. Suggests what an auditor should investigate

Anomaly Details:
- Type: {anomaly_type}
- Entity: {entity_type}
- Severity: {severity}
- Details: {details}

"""
        if context:
            prompt += f"Additional Context: {context}\n"

        prompt += """
Provide a concise explanation (2-3 sentences) suitable for a government transparency dashboard.
Focus on factual observations without making accusations.
"""
        return prompt

    def _generate_template_explanation(
        self,
        anomaly_type: str,
        entity_type: str,
        severity: str,
        details: Dict[str, Any],
    ) -> str:
        """Generate a template explanation when LLM is unavailable."""

        explanations = {
            "SINGLE_BIDDER_HIGH_VALUE": (
                f"High-value contract awarded with only one bidder. "
                f"Value: NGN {details.get('value', 0):,.2f}. "
                f"Single-bidder contracts may indicate limited competition or bid rigging."
            ),
            "VALUE_OVERRUN": (
                f"Contract value exceeds original estimate by {details.get('overrun_percentage', 0):.1f}%. "
                f"Significant cost overruns may indicate poor planning or scope manipulation."
            ),
            "POTENTIAL_SPLIT_CONTRACT": (
                f"Multiple contracts near threshold value detected in {details.get('ministry_code', 'ministry')}. "
                f"This pattern may indicate intentional contract splitting to avoid procurement thresholds."
            ),
            "REPEAT_VENDOR_CONCENTRATION": (
                f"Vendor has won {details.get('win_percentage', 0):.1f}% of contracts from one ministry. "
                f"High vendor concentration may indicate favoritism or collusion."
            ),
            "FISCAL_YEAR_END_SURGE": (
                f"Large expenditure of NGN {details.get('amount', 0):,.2f} recorded in December. "
                f"Year-end spending surges may indicate rushed procurement or budget manipulation."
            ),
            "SUSPICIOUSLY_ROUND_AMOUNT": (
                f"Contract amount has {details.get('trailing_zeros', 0)} trailing zeros. "
                f"Unusually round amounts may indicate estimated rather than competitive pricing."
            ),
            "STATISTICAL_OUTLIER": (
                f"This {entity_type.lower()} shows unusual patterns compared to historical data. "
                f"Statistical analysis flagged it as an outlier with confidence score above threshold."
            ),
        }

        return explanations.get(
            anomaly_type,
            f"Anomaly of type '{anomaly_type}' detected for {entity_type} with {severity} severity. "
            f"Review recommended."
        )


_explainer: Optional[AnomalyExplainer] = None


def get_explainer() -> AnomalyExplainer:
    """Get the singleton explainer instance."""
    global _explainer
    if _explainer is None:
        _explainer = AnomalyExplainer()
    return _explainer
