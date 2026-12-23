"""Validate normalized, synthetic swap quote observations offline."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

@dataclass(frozen=True)
class Policy:
    max_age_ms: int = 5000
    max_slot_lag: int = 20
    max_impact_bps: Decimal = Decimal("100")
    max_divergence_bps: Decimal = Decimal("50")


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected nonnegative integer")
    return value


def decimal(value):
    if type(value) is not str or len(value) > 64:
        raise ValueError("expected decimal string")
    try:
        n = Decimal(value)
    except InvalidOperation as e:
        raise ValueError("invalid decimal") from e
    if not n.is_finite() or abs(n) > Decimal("1e30") or (n and abs(n) < Decimal("1e-30")):
        raise ValueError("invalid decimal range")
    return n


def evaluate(case, policy=Policy()):
    """Return an ordered tuple of independent observations; PASS is not trade authorization."""
    if not isinstance(case, dict):
        return ("INVALID_INPUT",)
    try:
        status = case["status"]
        if status not in ("ok", "no_route", "timeout", "rate_limited", "error"):
            raise ValueError("invalid status")
        if status != "ok":
            return ({"no_route":"NO_ROUTE", "timeout":"TIMEOUT", "rate_limited":"RATE_LIMITED", "error":"UPSTREAM_ERROR"}[status],)
        if not all(isinstance(case[k], str) and case[k] for k in ("input_asset", "output_asset", "quoted_input_asset", "quoted_output_asset")):
            raise ValueError("invalid asset")
        received, quoted = integer(case["observed_ms"]), integer(case["quote_ms"])
        observed_slot, quote_slot = integer(case["observed_slot"]), integer(case["quote_slot"])
        amount, quote_amount = integer(case["input_amount"]), integer(case["quoted_input_amount"])
        output, threshold = integer(case["output_amount"]), integer(case["min_output_amount"])
        impact, reference = decimal(case["impact_bps"]), decimal(case["reference_output_amount"])
        if amount == 0 or quote_amount == 0 or output == 0 or threshold == 0 or reference <= 0 or threshold > output or impact < 0:
            raise ValueError("invalid quote amount or impact")
    except (KeyError, ValueError, TypeError, ArithmeticError):
        return ("INVALID_INPUT",)
    findings=[]
    if (case["input_asset"],case["output_asset"]) != (case["quoted_input_asset"],case["quoted_output_asset"]): findings.append("ASSET_MISMATCH")
    if amount != quote_amount: findings.append("AMOUNT_MISMATCH")
    if quoted > received: findings.append("FUTURE_TIMESTAMP")
    elif received - quoted > policy.max_age_ms: findings.append("STALE_QUOTE")
    if quote_slot > observed_slot: findings.append("FUTURE_SLOT")
    elif observed_slot - quote_slot > policy.max_slot_lag: findings.append("STALE_SLOT")
    if impact > policy.max_impact_bps: findings.append("HIGH_PRICE_IMPACT")
    if abs(Decimal(output) - reference) * 10000 > reference * policy.max_divergence_bps: findings.append("PRICE_DIVERGENCE")
    return tuple(findings) or ("PASS",)
