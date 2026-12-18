#!/usr/bin/env python3
"""Deterministic Business & Financial Calculator CLI (pure Python >= 3.8 stdlib).

Subcommands:
  unit-economics  Monthly gross profit, LTV, LTV:CAC, GM-adjusted CAC payback,
                  annualized churn parity, and 5-row churn/CAC sensitivity matrix.
  runway-pnl      Monthly P&L and cash runway projection (1..36 months) across
                  bear, base, and bull scenarios with optional annualized NDR.
  tam-sam-som     Bottom-up TAM, SAM, SOM, and optional top-down delta check.

Reads JSON from --input <path> or stdin ('-'). Emits deterministic JSON on stdout
and structured JSON errors on stderr with exit code 1 on validation failures.
All ratios/rates are normalized floats (e.g., 0.75 for 75%, 0.05 for 5%).
"""

import argparse
import json
import math
import sys
from typing import Any, Dict, List, Mapping, Optional, Tuple

SCENARIO_NAMES: Tuple[str, str, str] = ("bear", "base", "bull")
MAX_HORIZON_MONTHS: int = 36
MAX_LTV_HORIZON_MONTHS: float = 600.0
MAX_GROWTH_RATE: float = 5.0
MIN_GROWTH_RATE: float = -0.99
SENSITIVITY_FACTOR: float = 0.20


class CalcError(ValueError):
    """Domain or input validation error emitted as structured JSON."""


def _reject_json_constant(token: str) -> Any:
    """Reject non-standard JSON constants (NaN, Infinity, -Infinity)."""
    raise CalcError(f"Non-finite JSON constant rejected: {token}")


def _load_payload(input_path: str) -> Dict[str, Any]:
    """Load and validate root JSON object from a file path or stdin ('-')."""
    try:
        if input_path == "-":
            raw = sys.stdin.read()
        else:
            with open(input_path, "r", encoding="utf-8") as handle:
                raw = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise CalcError(f"Failed to read input '{input_path}': {exc}") from exc
    if not raw.strip():
        raise CalcError("Input JSON is empty.")
    try:
        data = json.loads(raw, parse_constant=_reject_json_constant)
    except CalcError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise CalcError(f"Invalid JSON input: {exc}") from exc
    if not isinstance(data, dict):
        raise CalcError("Root JSON payload must be an object.")
    return data


def _validate_num(
    val: Any,
    label: str,
    lo: Optional[float] = None,
    lo_excl: bool = False,
    hi: Optional[float] = None,
    hi_excl: bool = False,
) -> float:
    """Validate finite numeric bounds, strictly rejecting booleans and strings."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise CalcError(f"Field '{label}' must be a finite number.")
    try:
        num = float(val)
    except OverflowError as exc:
        raise CalcError(f"Field '{label}' overflows finite float.") from exc
    if not math.isfinite(num):
        raise CalcError(f"Field '{label}' must be finite (got {val!r}).")
    if lo is not None and ((lo_excl and num <= lo) or (not lo_excl and num < lo)):
        raise CalcError(f"Field '{label}' must be {'>' if lo_excl else '>='} {lo} (got {num}).")
    if hi is not None and ((hi_excl and num >= hi) or (not hi_excl and num > hi)):
        raise CalcError(f"Field '{label}' must be {'<' if hi_excl else '<='} {hi} (got {num}).")
    return num


def _req_num(
    obj: Mapping[str, Any], key: str, lo: Optional[float] = None, lo_excl: bool = False,
    hi: Optional[float] = None, hi_excl: bool = False,
) -> float:
    """Extract and validate a required finite float field."""
    if key not in obj:
        raise CalcError(f"Missing required field: '{key}'.")
    return _validate_num(obj[key], key, lo=lo, lo_excl=lo_excl, hi=hi, hi_excl=hi_excl)


def _opt_num(
    obj: Mapping[str, Any], key: str, default: Optional[float] = None,
    lo: Optional[float] = None, lo_excl: bool = False, hi: Optional[float] = None,
) -> Optional[float]:
    """Extract an optional finite float field; returns default if absent/null."""
    if key not in obj or obj[key] is None:
        return default
    return _validate_num(obj[key], key, lo=lo, lo_excl=lo_excl, hi=hi)


def _req_int(obj: Mapping[str, Any], key: str, lo: int, hi: Optional[int] = None) -> int:
    """Extract a strict integer (rejecting booleans and floats)."""
    if key not in obj:
        raise CalcError(f"Missing required field: '{key}'.")
    val = obj[key]
    if isinstance(val, bool) or not isinstance(val, int):
        raise CalcError(f"Field '{key}' must be an integer.")
    if val < lo or (hi is not None and val > hi):
        bound = f"[{lo}, {hi}]" if hi is not None else f">= {lo}"
        raise CalcError(f"Field '{key}' must be {bound} (got {val}).")
    return val


def _r(value: float, digits: int = 4) -> float:
    """Validate finiteness and round deterministically (normalizing -0.0 to 0.0)."""
    if not math.isfinite(value):
        raise CalcError("Computation produced a non-finite value.")
    rounded = round(value, digits)
    return 0.0 if rounded == 0.0 else rounded


def _unit_row(
    label: str, monthly_gp: float, churn: float, cac: float,
    ltv_horizon: Optional[float], churn_clamped: bool = False,
) -> Dict[str, Any]:
    """Compute LTV, LTV:CAC, and GM-adjusted CAC payback for one parameter row."""
    if monthly_gp <= 0.0:
        raise CalcError("arpu * gross_margin underflowed to zero.")
    if churn > 0.0:
        ltv = monthly_gp / churn
    elif ltv_horizon is not None:
        ltv = monthly_gp * ltv_horizon
    else:
        raise CalcError(
            "monthly_churn_rate is 0; provide positive 'ltv_horizon_months' "
            "to avoid zero-denominator LTV."
        )
    return {
        "scenario": label,
        "monthly_churn_rate": _r(churn, 6),
        "churn_clamped": churn_clamped,
        "cac": _r(cac, 2),
        "ltv": _r(ltv, 2),
        "ltv_to_cac_ratio": _r(ltv / cac, 4),
        "cac_payback_months": _r(cac / monthly_gp, 4),
    }


def calc_unit_economics(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute recurring unit economics and a 5-row churn/CAC sensitivity matrix.

    Enforces gross_margin in (0, 1] and divides CAC strictly by monthly gross
    profit (arpu * gross_margin), never raw ARPU. Zero churn requires explicit
    ltv_horizon_months in (0, 600].
    """
    arpu = _req_num(payload, "arpu", lo=0.0, lo_excl=True)
    gm = _req_num(payload, "gross_margin", lo=0.0, lo_excl=True, hi=1.0)
    churn = _req_num(payload, "monthly_churn_rate", lo=0.0, hi=1.0)
    cac = _req_num(payload, "cac", lo=0.0, lo_excl=True)
    ltv_horizon = _opt_num(payload, "ltv_horizon_months", lo=0.0, lo_excl=True, hi=MAX_LTV_HORIZON_MONTHS)

    monthly_gp = arpu * gm
    if monthly_gp <= 0.0:
        raise CalcError("arpu * gross_margin underflowed to zero.")
    base_row = _unit_row("base", monthly_gp, churn, cac, ltv_horizon)
    hi_churn_raw = churn * (1.0 + SENSITIVITY_FACTOR)
    sensitivity = [
        base_row,
        _unit_row("churn_minus_20pct", monthly_gp, churn * (1.0 - SENSITIVITY_FACTOR), cac, ltv_horizon),
        _unit_row("churn_plus_20pct", monthly_gp, min(1.0, hi_churn_raw), cac, ltv_horizon, hi_churn_raw > 1.0),
        _unit_row("cac_minus_20pct", monthly_gp, churn, cac * (1.0 - SENSITIVITY_FACTOR), ltv_horizon),
        _unit_row("cac_plus_20pct", monthly_gp, churn, cac * (1.0 + SENSITIVITY_FACTOR), ltv_horizon),
    ]
    return {
        "subcommand": "unit-economics",
        "inputs": {
            "arpu": _r(arpu, 2),
            "gross_margin": _r(gm, 6),
            "monthly_churn_rate": _r(churn, 6),
            "cac": _r(cac, 2),
            "ltv_horizon_months": _r(ltv_horizon, 2) if ltv_horizon is not None else None,
        },
        "ltv_method": "steady_state_churn" if churn > 0.0 else "explicit_horizon",
        "monthly_gross_profit_per_customer": _r(monthly_gp, 2),
        "ltv": base_row["ltv"],
        "cac": base_row["cac"],
        "ltv_to_cac_ratio": base_row["ltv_to_cac_ratio"],
        "cac_payback_months": base_row["cac_payback_months"],
        "implied_annual_churn_rate": _r(1.0 - ((1.0 - churn) ** 12), 6),
        "sensitivity_matrix": sensitivity,
    }


def _project_scenario(
    name: str, starting_cash: float, starting_revenue: float, horizon_months: int,
    defaults: Mapping[str, Any], cfg: Any,
) -> Dict[str, Any]:
    """Run monthly P&L and cash runway projection for one named scenario."""
    if not isinstance(cfg, Mapping):
        raise CalcError(f"Scenario '{name}' must be a JSON object.")
    growth = _req_num(cfg, "monthly_growth_rate", lo=MIN_GROWTH_RATE, hi=MAX_GROWTH_RATE)
    gm = _opt_num(cfg, "gross_margin", default=defaults["gm"], lo=0.0, hi=1.0)
    fixed_opex = _opt_num(cfg, "fixed_opex", default=defaults["fixed_opex"], lo=0.0)
    var_pct = _opt_num(cfg, "variable_opex_pct", default=defaults["var_pct"], lo=0.0, hi=1.0)
    churn = _opt_num(cfg, "monthly_churn_rate", default=defaults["churn"], lo=0.0, hi=1.0)
    expansion = _opt_num(cfg, "monthly_expansion_rate", default=defaults["expansion"], lo=0.0, hi=1.0)
    assert gm is not None and fixed_opex is not None and var_pct is not None

    if expansion is not None and churn is None:
        raise CalcError(
            f"Scenario '{name}': monthly_expansion_rate requires monthly_churn_rate for NRR calculation."
        )
    eff_expansion = 0.0 if expansion is None else expansion
    ndr_pct: Optional[float] = None
    if churn is not None:
        monthly_retention = 1.0 - churn + eff_expansion
        if monthly_retention < 0.0:
            raise CalcError(f"Scenario '{name}' produces negative monthly retention.")
        ndr_pct = _r((monthly_retention ** 12) * 100.0, 2)

    revenue, cash = starting_revenue, starting_cash
    break_even: Optional[int] = None
    runway: Optional[int] = None
    min_cash = float("inf")
    months: List[Dict[str, Any]] = []
    for month in range(1, horizon_months + 1):
        revenue *= 1.0 + growth
        gp = revenue * gm
        var_opex = revenue * var_pct
        net_burn = fixed_opex + var_opex - gp
        cash -= net_burn
        if break_even is None and net_burn <= 0.0:
            break_even = month
        if runway is None and cash <= 0.0:
            runway = month
        min_cash = min(min_cash, cash)
        months.append({
            "month": month, "revenue": _r(revenue, 2), "gross_profit": _r(gp, 2),
            "fixed_opex": _r(fixed_opex, 2), "variable_opex": _r(var_opex, 2),
            "net_burn": _r(net_burn, 2), "cash_balance": _r(cash, 2),
        })

    return {
        "assumptions": {
            "monthly_growth_rate": _r(growth, 6), "gross_margin": _r(gm, 6),
            "fixed_opex": _r(fixed_opex, 2), "variable_opex_pct": _r(var_pct, 6),
            "monthly_churn_rate": _r(churn, 6) if churn is not None else None,
            "monthly_expansion_rate": _r(eff_expansion, 6) if churn is not None else None,
        },
        "break_even_month": break_even,
        "runway_months": runway,
        "ending_cash": _r(cash, 2),
        "min_cash": _r(min_cash, 2),
        "peak_funding_need": _r(max(0.0, -min_cash), 2),
        "net_dollar_retention_pct": ndr_pct,
        "monthly_projection": months,
    }


def calc_runway_pnl(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Project 1..36 months of P&L and cash runway across bear, base, and bull.

    Sign convention: net_burn = fixed_opex + variable_opex - gross_profit.
    Positive net_burn consumes cash; negative net_burn generates cash.
    Month 1 applies monthly_growth_rate to starting_monthly_revenue.
    """
    starting_cash = _req_num(payload, "starting_cash", lo=0.0)
    horizon = _req_int(payload, "horizon_months", lo=1, hi=MAX_HORIZON_MONTHS)
    starting_rev = _req_num(payload, "starting_monthly_revenue", lo=0.0)
    defaults = {
        "gm": _req_num(payload, "gross_margin", lo=0.0, hi=1.0),
        "fixed_opex": _req_num(payload, "fixed_opex", lo=0.0),
        "var_pct": _opt_num(payload, "variable_opex_pct", default=0.0, lo=0.0, hi=1.0),
        "churn": _opt_num(payload, "monthly_churn_rate", default=None, lo=0.0, hi=1.0),
        "expansion": _opt_num(payload, "monthly_expansion_rate", default=None, lo=0.0, hi=1.0),
    }

    raw_scenarios = payload.get("scenarios")
    if not isinstance(raw_scenarios, Mapping):
        raise CalcError("Missing required 'scenarios' object containing 'bear', 'base', and 'bull'.")
    missing = [name for name in SCENARIO_NAMES if name not in raw_scenarios]
    if missing:
        raise CalcError(f"Missing required scenario(s): {', '.join(missing)}.")
    extra = sorted(k for k in raw_scenarios.keys() if k not in SCENARIO_NAMES)
    if extra:
        raise CalcError(f"Unexpected scenario key(s): {', '.join(extra)}.")

    results = {
        name: _project_scenario(name, starting_cash, starting_rev, horizon, defaults, raw_scenarios[name])
        for name in SCENARIO_NAMES
    }
    return {
        "subcommand": "runway-pnl",
        "horizon_months": horizon,
        "starting_cash": _r(starting_cash, 2),
        "starting_monthly_revenue": _r(starting_rev, 2),
        "net_burn_sign_convention": "positive=cash_outflow, negative=cash_surplus",
        "scenarios": results,
    }


def calc_tam_sam_som(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute bottom-up TAM, SAM, SOM, and optional top-down variance check."""
    accounts = _req_int(payload, "target_accounts", lo=1)
    acv = _req_num(payload, "annual_contract_value", lo=0.0, lo_excl=True)
    sam_share = _req_num(payload, "sam_share", lo=0.0, lo_excl=True, hi=1.0)
    som_share = _req_num(payload, "som_share", lo=0.0, lo_excl=True, hi=1.0)
    top_down = _opt_num(payload, "top_down_tam", lo=0.0, lo_excl=True)

    try:
        accounts_f = float(accounts)
    except OverflowError as exc:
        raise CalcError("Field 'target_accounts' overflows finite float.") from exc
    tam = accounts_f * acv
    sam = tam * sam_share
    som = sam * som_share
    delta_pct: Optional[float] = None
    alignment: Optional[str] = None
    if top_down is not None:
        raw_delta = ((tam - top_down) / top_down) * 100.0
        delta_pct = _r(raw_delta, 2)
        alignment = "diverges_gt_25pct" if abs(raw_delta) > 25.0 else "aligned"

    return {
        "subcommand": "tam-sam-som",
        "inputs": {
            "target_accounts": accounts, "annual_contract_value": _r(acv, 2),
            "sam_share": _r(sam_share, 6), "som_share": _r(som_share, 6),
            "top_down_tam": _r(top_down, 2) if top_down is not None else None,
        },
        "tam": _r(tam, 2), "sam": _r(sam, 2), "som": _r(som, 2),
        "top_down_delta_pct": delta_pct, "top_down_alignment": alignment,
    }


def _build_parser() -> argparse.ArgumentParser:
    """Construct CLI parser with subcommands sharing --input."""
    parser = argparse.ArgumentParser(
        prog="business_calc.py",
        description="Deterministic business, unit-economics, runway, and TAM/SAM/SOM calculator.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)
    for name, help_text in (
        ("unit-economics", "Compute LTV, LTV:CAC, GM-adjusted payback, and sensitivity matrix."),
        ("runway-pnl", "Project 1..36 month P&L and cash runway across bear/base/bull."),
        ("tam-sam-som", "Compute bottom-up TAM, SAM, SOM, and optional top-down delta."),
    ):
        sub = subparsers.add_parser(name, help=help_text)
        sub.add_argument("--input", default="-", help="JSON file path or '-' for stdin (default).")
    return parser


DISPATCH = {
    "unit-economics": calc_unit_economics,
    "runway-pnl": calc_runway_pnl,
    "tam-sam-som": calc_tam_sam_som,
}


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint returning 0 on success and 1 on validation/domain error."""
    args = _build_parser().parse_args(argv)
    try:
        result = DISPATCH[args.subcommand](_load_payload(args.input))
        sys.stdout.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
        return 0
    except CalcError as exc:
        err = {"status": "error", "subcommand": args.subcommand, "error": str(exc)}
        sys.stderr.write(json.dumps(err, sort_keys=True, allow_nan=False) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
