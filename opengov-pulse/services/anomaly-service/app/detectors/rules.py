"""
Business rule-based anomaly detection.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from decimal import Decimal


@dataclass
class RuleViolation:
    entity_id: str
    entity_type: str
    rule_name: str
    severity: str
    description: str
    details: Dict[str, Any]


class RuleEngine:
    """
    Rule-based anomaly detection engine.
    Checks for known patterns of suspicious activity.
    """

    def __init__(self):
        self.rules = [
            self._rule_single_bidder,
            self._rule_value_overrun,
            self._rule_split_contracts,
            self._rule_repeat_vendor,
            self._rule_late_spending,
            self._rule_round_amounts,
        ]

    def check_all_rules(self, context: Dict[str, Any]) -> List[RuleViolation]:
        """Run all rules against the provided context."""
        violations = []
        for rule in self.rules:
            try:
                result = rule(context)
                if result:
                    violations.extend(result if isinstance(result, list) else [result])
            except Exception:
                pass
        return violations

    def _rule_single_bidder(self, context: Dict) -> Optional[List[RuleViolation]]:
        """Flag procurements with only one bidder above threshold value."""
        procurements = context.get("procurements", [])
        threshold = Decimal("50000000")
        violations = []

        for p in procurements:
            if p.get("bidders_count") == 1:
                value = Decimal(str(p.get("contract_value") or p.get("estimated_value") or 0))
                if value >= threshold:
                    violations.append(RuleViolation(
                        entity_id=str(p.get("id")),
                        entity_type="PROCUREMENT",
                        rule_name="SINGLE_BIDDER_HIGH_VALUE",
                        severity="HIGH",
                        description=f"Single bidder contract worth NGN {value:,.2f}",
                        details={
                            "value": float(value),
                            "tender_number": p.get("tender_number"),
                            "winner_vendor_id": str(p.get("winner_vendor_id")),
                        },
                    ))

        return violations if violations else None

    def _rule_value_overrun(self, context: Dict) -> Optional[List[RuleViolation]]:
        """Flag contracts significantly over estimated value."""
        procurements = context.get("procurements", [])
        threshold = 0.3
        violations = []

        for p in procurements:
            estimated = Decimal(str(p.get("estimated_value") or 0))
            contract = Decimal(str(p.get("contract_value") or 0))

            if estimated > 0 and contract > 0:
                overrun = (contract - estimated) / estimated
                if overrun > threshold:
                    violations.append(RuleViolation(
                        entity_id=str(p.get("id")),
                        entity_type="PROCUREMENT",
                        rule_name="VALUE_OVERRUN",
                        severity="MEDIUM" if overrun < 0.5 else "HIGH",
                        description=f"Contract value exceeds estimate by {overrun*100:.1f}%",
                        details={
                            "estimated_value": float(estimated),
                            "contract_value": float(contract),
                            "overrun_percentage": float(overrun * 100),
                            "tender_number": p.get("tender_number"),
                        },
                    ))

        return violations if violations else None

    def _rule_split_contracts(self, context: Dict) -> Optional[List[RuleViolation]]:
        """Detect potential contract splitting to avoid thresholds."""
        procurements = context.get("procurements", [])
        threshold = Decimal("10000000")
        window_days = 30
        violations = []

        ministry_contracts = {}
        for p in procurements:
            ministry = p.get("ministry_code")
            if ministry:
                if ministry not in ministry_contracts:
                    ministry_contracts[ministry] = []
                ministry_contracts[ministry].append(p)

        for ministry, contracts in ministry_contracts.items():
            contracts.sort(key=lambda x: x.get("publication_date") or "")

            for i, c1 in enumerate(contracts):
                similar = []
                for c2 in contracts[i+1:]:
                    v1 = Decimal(str(c1.get("contract_value") or 0))
                    v2 = Decimal(str(c2.get("contract_value") or 0))

                    if threshold * Decimal("0.9") <= v1 <= threshold * Decimal("1.1"):
                        if threshold * Decimal("0.9") <= v2 <= threshold * Decimal("1.1"):
                            similar.append(c2)

                if len(similar) >= 2:
                    violations.append(RuleViolation(
                        entity_id=str(c1.get("id")),
                        entity_type="PROCUREMENT",
                        rule_name="POTENTIAL_SPLIT_CONTRACT",
                        severity="HIGH",
                        description=f"Multiple contracts near threshold value in {ministry}",
                        details={
                            "ministry_code": ministry,
                            "contract_count": len(similar) + 1,
                            "threshold": float(threshold),
                        },
                    ))
                    break

        return violations if violations else None

    def _rule_repeat_vendor(self, context: Dict) -> Optional[List[RuleViolation]]:
        """Flag vendors winning excessive contracts from same ministry."""
        procurements = context.get("procurements", [])
        threshold_count = 5
        threshold_percentage = 0.3
        violations = []

        ministry_vendor_wins = {}
        ministry_total = {}

        for p in procurements:
            if p.get("status") == "AWARDED" and p.get("winner_vendor_id"):
                ministry = p.get("ministry_code")
                vendor = str(p.get("winner_vendor_id"))

                if ministry not in ministry_vendor_wins:
                    ministry_vendor_wins[ministry] = {}
                    ministry_total[ministry] = 0

                ministry_vendor_wins[ministry][vendor] = ministry_vendor_wins[ministry].get(vendor, 0) + 1
                ministry_total[ministry] += 1

        for ministry, vendors in ministry_vendor_wins.items():
            total = ministry_total[ministry]
            for vendor, count in vendors.items():
                if count >= threshold_count and count / total >= threshold_percentage:
                    violations.append(RuleViolation(
                        entity_id=vendor,
                        entity_type="VENDOR",
                        rule_name="REPEAT_VENDOR_CONCENTRATION",
                        severity="MEDIUM",
                        description=f"Vendor won {count}/{total} contracts ({count/total*100:.1f}%) from {ministry}",
                        details={
                            "ministry_code": ministry,
                            "win_count": count,
                            "total_contracts": total,
                            "win_percentage": count / total * 100,
                        },
                    ))

        return violations if violations else None

    def _rule_late_spending(self, context: Dict) -> Optional[List[RuleViolation]]:
        """Flag unusual spending patterns at fiscal year end."""
        spending = context.get("spending", [])
        budget_data = context.get("budget", {})
        violations = []

        for s in spending:
            spending_date = s.get("spending_date")
            if spending_date and hasattr(spending_date, 'month') and spending_date.month == 12:
                amount = Decimal(str(s.get("amount", 0)))
                if amount > Decimal("100000000"):
                    violations.append(RuleViolation(
                        entity_id=str(s.get("id")),
                        entity_type="SPENDING",
                        rule_name="FISCAL_YEAR_END_SURGE",
                        severity="MEDIUM",
                        description=f"Large spending (NGN {amount:,.2f}) in December",
                        details={
                            "amount": float(amount),
                            "budget_id": str(s.get("budget_id")),
                            "spending_date": str(spending_date),
                        },
                    ))

        return violations if violations else None

    def _rule_round_amounts(self, context: Dict) -> Optional[List[RuleViolation]]:
        """Flag suspiciously round contract amounts."""
        procurements = context.get("procurements", [])
        violations = []

        for p in procurements:
            value = Decimal(str(p.get("contract_value") or 0))
            if value >= Decimal("10000000"):
                value_str = str(int(value))
                trailing_zeros = len(value_str) - len(value_str.rstrip('0'))

                if trailing_zeros >= 6:
                    violations.append(RuleViolation(
                        entity_id=str(p.get("id")),
                        entity_type="PROCUREMENT",
                        rule_name="SUSPICIOUSLY_ROUND_AMOUNT",
                        severity="LOW",
                        description=f"Contract amount NGN {value:,.2f} has {trailing_zeros} trailing zeros",
                        details={
                            "value": float(value),
                            "trailing_zeros": trailing_zeros,
                            "tender_number": p.get("tender_number"),
                        },
                    ))

        return violations if violations else None
