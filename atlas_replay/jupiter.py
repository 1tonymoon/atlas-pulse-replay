"""Offline adapter for saved Jupiter V2 Order and legacy V1 Quote observations.
No network, transaction construction, signing, API keys or wallet access.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from .core import Policy
from .__main__ import unique_object


def atomic(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,20}", value):
        raise ValueError("atomic amount must be an unsigned decimal string")
    result = int(value)
    if not 0 < result < 2**64:
        raise ValueError("amount outside positive u64")
    return result


def number(value):
    if type(value) not in (str, int, float, Decimal) or len(str(value)) > 80:
        raise ValueError("invalid decimal")
    result = Decimal(str(value))
    if not result.is_finite() or abs(result) > Decimal("1e30") or (result != 0 and abs(result) < Decimal("1e-30")) or abs(result.as_tuple().exponent) > 100:
        raise ValueError("invalid decimal")
    return result


def integer(value):
    if type(value) is not int or not 0 <= value <= 2**63-1:
        raise ValueError("invalid integer")
    return value


def identifier(value):
    if not isinstance(value, str) or not value or len(value)>128:
        raise ValueError("invalid asset identifier")
    return value


def inspect_capture(capture, policy=Policy()):
    """Return stable findings and unavailable checks, never sensitive payload fields.

    A capture supplies request and observation metadata separately from Jupiter's
    response. V2 priceImpact is percent points; legacy priceImpactPct is a ratio.
    The magnitude in basis points is tested against a sample policy.
    """
    findings, skipped = [], []
    try:
        if not isinstance(capture, dict) or capture.get("format") not in ("jupiter-v2-order", "jupiter-v1-quote"):
            raise ValueError("unsupported capture")
        version=capture["format"]
        response=capture.get("response", {})
        if not isinstance(response, dict): raise ValueError("invalid response")
        # This adapter handles quote-only data. Never accept transaction-bearing captures.
        if any(response.get(key) not in (None, "") for key in ("transaction", "taker", "receiver", "payer", "signature")):
            return {"findings":["NON_QUOTE_PAYLOAD"],"not_checked":[]}
        if capture.get("transport") == "timeout":
            return {"findings":["TIMEOUT"],"not_checked":[]}
        status=integer(capture["http_status"])
        if not 100 <= status <= 599: raise ValueError("invalid HTTP status")
        if status != 200:
            code = "RATE_LIMITED" if status == 429 else "TIMEOUT" if status == 408 else "UPSTREAM_ERROR"
            return {"findings":[code],"not_checked":[]}
        if response.get("error") or response.get("errorCode") or response.get("errorMessage"):
            return {"findings":["UPSTREAM_ERROR"],"not_checked":[]}
        request=capture["request"]
        if not isinstance(request,dict) or any(request.get(k) not in (None,"") for k in ("taker","receiver","payer","signature","privateKey")):
            return {"findings":["NON_QUOTE_PAYLOAD"],"not_checked":[]}
        if response.get("swapMode") != "ExactIn":
            return {"findings":["UNSUPPORTED_SWAP_MODE"],"not_checked":[]}
        req_in, req_out=identifier(request["inputMint"]),identifier(request["outputMint"])
        quote_in, quote_out=identifier(response["inputMint"]),identifier(response["outputMint"])
        req_amount, quote_amount=atomic(request["amount"]),atomic(response["inAmount"])
        output, minimum=atomic(response["outAmount"]),atomic(response["otherAmountThreshold"])
        if minimum > output: raise ValueError("minimum exceeds output")
        route=response["routePlan"]
        if not isinstance(route,list) or any(not isinstance(x,dict) for x in route): raise ValueError("invalid route")
        if (req_in, req_out)!=(quote_in,quote_out): findings.append("ASSET_MISMATCH")
        if req_amount != quote_amount: findings.append("AMOUNT_MISMATCH")
        if not route: findings.append("EMPTY_ROUTE_PLAN")
        if version == "jupiter-v2-order" and "priceImpact" in response:
            impact=abs(number(response["priceImpact"])) * 100
        else:
            impact=abs(number(response["priceImpactPct"])) * 10000
        if impact > policy.max_impact_bps: findings.append("HIGH_PRICE_IMPACT")
        received=integer(capture["quote_received_ms"])
        observed=integer(capture["evaluated_ms"])
        if received > observed: findings.append("FUTURE_TIMESTAMP")
        elif observed-received>policy.max_age_ms: findings.append("STALE_QUOTE")
        if "contextSlot" in response and "observed_slot" in capture:
            slot, current=integer(response["contextSlot"]),integer(capture["observed_slot"])
            if slot > current: findings.append("FUTURE_SLOT")
            elif current-slot>policy.max_slot_lag: findings.append("STALE_SLOT")
        else:
            skipped.append("SLOT_FRESHNESS")
        reference=capture.get("reference_output_amount")
        if reference is None:
            skipped.append("REFERENCE_DIVERGENCE")
        else:
            ref=atomic(reference)
            if abs(Decimal(output)-ref)*10000 > Decimal(ref)*policy.max_divergence_bps:
                findings.append("PRICE_DIVERGENCE")
        expiry=response.get("expireAt")
        if expiry is not None:
            if not isinstance(expiry,str): raise ValueError("invalid expiry")
            dt=datetime.fromisoformat(expiry.replace("Z","+00:00"))
            if dt.tzinfo is None: raise ValueError("expiry timezone required")
            now=datetime.fromtimestamp(observed/1000, timezone.utc)
            if now>=dt: findings.append("QUOTE_EXPIRED")
        else:
            skipped.append("EXPIRY")
        return {"findings":findings or ["PASS"],"not_checked":skipped,"impact_bps":format(impact,"f")}
    except (KeyError,ValueError,TypeError,ArithmeticError,InvalidOperation,OSError,OverflowError):
        return {"findings":["INVALID_INPUT"],"not_checked":[]}


def main(argv=None):
    ap=argparse.ArgumentParser(description="Replay a saved Jupiter quote-only capture suite")
    ap.add_argument("file",type=Path)
    args=ap.parse_args(argv)
    try:
        suite=json.loads(args.file.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_float=Decimal)
        if not isinstance(suite,dict) or suite.get("schema_version")!=1 or not isinstance(suite.get("cases"),list) or not suite["cases"]:
            raise ValueError("invalid suite")
        results=[]; seen=set()
        for c in suite["cases"]:
            if not isinstance(c,dict) or not isinstance(c.get("id"),str) or not c["id"] or c["id"] in seen:
                raise ValueError("invalid or duplicate ID")
            seen.add(c["id"])
            if not isinstance(c.get("expected"),dict) or not isinstance(c["expected"].get("findings"),list) or not isinstance(c["expected"].get("not_checked"),list):
                raise ValueError("expected findings and skipped checks required")
            output=inspect_capture(c.get("capture"))
            match=all(output.get(k)==v for k,v in c["expected"].items())
            results.append({"id":c["id"],"actual":output,"match":match})
        count=sum(x["match"] for x in results)
        print(json.dumps({"cases":len(results),"matched":count,"results":results},sort_keys=True,indent=2))
        return 0 if count==len(results) else 1
    except (OSError,ValueError,UnicodeError):
        print("Invalid capture suite",file=sys.stderr); return 2

if __name__=="__main__": sys.exit(main())
