#!/usr/bin/env python3
"""
Credit-Cycle & Expiry-Risk Allocator for New Chandra Medical (Main Road, Phusro).
Reads shelf batch counts and khata credit records from data.csv and prints
a single-screen weekly action list for Manoj.
"""

import argparse
import csv
import math
import sys
from datetime import datetime

# --- Adjustable Thresholds & Scoring Weights (can be overridden via CLI) ---
URGENT_RETURN_DAYS = 14        # Flag RETURN_NOW if supplier return window closes within this many days
MIN_RETURN_STRIPS = 2          # Minimum full strips worth packing for a distributor return challan
LOW_STOCK_DAYS = 7             # Flag RUNNING_LOW if stock covers fewer than this many days
DEFAULT_WEEKLY_CASH_INR = 50000.0

OVER_LIMIT_WEIGHT = 30         # Priority boost if unpaid balance exceeds supplier credit limit
PENDING_RETURN_WEIGHT = 45     # Priority boost if we are returning near-expiry stock to this supplier


def parse_date(raw_str, row_num, field_name):
    """Parse M/D/YYYY or YYYY-MM-DD dates safely; return None if blank or invalid."""
    if not raw_str or not str(raw_str).strip():
        return None
    text = str(raw_str).strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    print(f"[WARN] Row {row_num}: invalid date '{text}' in '{field_name}' — skipping date.", file=sys.stderr)
    return None


def parse_float(raw_str, row_num, field_name):
    """Parse numeric fields safely; return None if blank or malformed."""
    if raw_str is None or not str(raw_str).strip():
        return None
    try:
        val = float(str(raw_str).strip())
        if math.isnan(val) or val < 0:
            raise ValueError("negative or NaN")
        return val
    except ValueError:
        print(f"[WARN] Row {row_num}: invalid number '{raw_str}' in '{field_name}' — treating as missing.", file=sys.stderr)
        return None


def assess_batch(row, row_num, today, urgent_days, min_return_strips, low_stock_days):
    """
    Evaluate a single shelf batch for expiry risk and returnability.
    Distributors reject cut blister strips, so only full strips (int(qty)) can be returned.
    """
    supplier = (row.get("retailer_name") or "").strip()
    product = (row.get("product_name") or "").strip()
    batch_no = (row.get("batch_no") or "").strip()

    if not supplier or not product or not batch_no:
        print(f"[WARN] Row {row_num}: missing supplier/product/batch — skipping row.", file=sys.stderr)
        return None

    qty = parse_float(row.get("quantity_on_hand_units"), row_num, "quantity_on_hand_units")
    weekly_demand = parse_float(row.get("average_weekly_demand_units"), row_num, "average_weekly_demand_units")
    expiry_date = parse_date(row.get("expiry_date_YYYY-MM-DD"), row_num, "expiry_date_YYYY-MM-DD")
    raw_return_deadline = parse_date(
        row.get("supplier_return_deadline_YYYY-MM-DD"), row_num, "supplier_return_deadline_YYYY-MM-DD"
    )

    if qty is None or weekly_demand is None or expiry_date is None:
        print(f"[WARN] Row {row_num} ({batch_no}): missing core stock/demand/expiry — skipping batch.", file=sys.stderr)
        return None

    # Cap return deadline at expiry date if khata entry is later than strip expiry
    if raw_return_deadline is None or raw_return_deadline > expiry_date:
        return_by = expiry_date
    else:
        return_by = raw_return_deadline

    days_to_expiry = (expiry_date - today).days
    days_to_return = (return_by - today).days
    daily_demand = weekly_demand / 7.0

    # Cut-strip rule (from Manoj's fieldwork): distributors refuse partial strips.
    # Assume the open cut piece sells first at the counter.
    full_strips = int(math.floor(qty + 1e-9))
    cut_piece = round(qty - full_strips, 2)

    if days_to_expiry <= 0:
        return {
            "status": "EXPIRED_QUARANTINE",
            "supplier": supplier,
            "product": product,
            "batch_no": batch_no,
            "qty": qty,
            "weekly_demand": weekly_demand,
            "full_strips": full_strips,
            "cut_piece": cut_piece,
            "return_qty": 0,
            "stuck": round(qty, 1),
            "return_by": return_by,
            "days_to_return": days_to_return,
            "days_to_expiry": days_to_expiry,
            "days_cover": 0.0,
        }

    will_sell = daily_demand * days_to_expiry
    stuck = max(0.0, qty - will_sell)

    # Keep enough full strips to cover expected sales after the cut piece sells first
    needed_full_strips = max(0, math.ceil(will_sell - cut_piece))
    return_qty = max(0, full_strips - needed_full_strips)
    days_cover = (qty / daily_demand) if daily_demand > 0 else float("inf")

    if return_qty >= min_return_strips and days_to_return >= 0:
        status = "RETURN_NOW" if days_to_return <= urgent_days else "RETURN_BEFORE"
    elif stuck > 0 or (return_qty > 0 and days_to_return < 0):
        status = "PUSH_COUNTER"
    elif days_cover < low_stock_days:
        status = "RUNNING_LOW"
    else:
        status = "HOLD_OK"

    return {
        "status": status,
        "supplier": supplier,
        "product": product,
        "batch_no": batch_no,
        "qty": qty,
        "weekly_demand": weekly_demand,
        "full_strips": full_strips,
        "cut_piece": cut_piece,
        "return_qty": return_qty,
        "stuck": round(stuck, 1),
        "return_by": return_by,
        "days_to_return": days_to_return,
        "days_to_expiry": days_to_expiry,
        "days_cover": round(days_cover, 1),
    }


def rank_supplier_bills(rows, today, suppliers_with_returns, over_limit_weight, pending_return_weight):
    """
    Aggregate unique supplier bills from data.csv and score them for weekly cash allocation.
    Note: data.csv has one row per batch, and multiple batches can share a supplier's bill.
    """
    bills = {}
    for idx, row in enumerate(rows, start=2):
        supplier = (row.get("retailer_name") or "").strip()
        if not supplier:
            continue

        outstanding = parse_float(row.get("retailer_outstanding_INR"), idx, "retailer_outstanding_INR")
        credit_limit = parse_float(row.get("retailer_credit_limit_INR"), idx, "retailer_credit_limit_INR")
        due_date = parse_date(
            row.get("oldest_unpaid_invoice_due_date_YYYY-MM-DD"), idx, "oldest_unpaid_invoice_due_date_YYYY-MM-DD"
        )
        batch_no = (row.get("batch_no") or "").strip()

        if supplier not in bills:
            bills[supplier] = {
                "supplier": supplier,
                "entries": [],
                "missing_batches": [],
            }

        if outstanding is None or credit_limit is None or due_date is None:
            if batch_no:
                bills[supplier]["missing_batches"].append(batch_no)
        else:
            key = (outstanding, credit_limit, due_date)
            if key not in bills[supplier]["entries"]:
                bills[supplier]["entries"].append(key)

    ranked = []
    for supplier, info in bills.items():
        has_return = supplier in suppliers_with_returns
        if not info["entries"]:
            ranked.append({
                "supplier": supplier,
                "known": False,
                "outstanding": None,
                "credit_limit": None,
                "due_date": None,
                "days_overdue": None,
                "over_limit": False,
                "has_return": has_return,
                "score": -9999,
                "missing_batches": info["missing_batches"],
            })
            continue

        # Take the most urgent unpaid invoice entry for this supplier
        best_entry = None
        best_score = -10**9
        for outstanding, credit_limit, due_date in info["entries"]:
            days_overdue = (today - due_date).days
            over_limit = outstanding > credit_limit
            score = (
                days_overdue
                + (over_limit_weight if over_limit else 0)
                + (pending_return_weight if has_return else 0)
            )
            if score > best_score:
                best_score = score
                best_entry = (outstanding, credit_limit, due_date, days_overdue, over_limit)

        outstanding, credit_limit, due_date, days_overdue, over_limit = best_entry
        ranked.append({
            "supplier": supplier,
            "known": True,
            "outstanding": outstanding,
            "credit_limit": credit_limit,
            "due_date": due_date,
            "days_overdue": days_overdue,
            "over_limit": over_limit,
            "has_return": has_return,
            "score": best_score,
            "missing_batches": info["missing_batches"],
        })

    ranked.sort(key=lambda b: (not b["known"], -b["score"], b["supplier"]))
    return ranked


def main():
    parser = argparse.ArgumentParser(
        description="Credit-Cycle & Expiry-Risk Allocator for New Chandra Medical (Phusro)"
    )
    parser.add_argument("--csv", default="data.csv", help="Path to shelf & khata CSV (default: data.csv)")
    parser.add_argument(
        "--today",
        default="2026-12-14",
        help="Reference date YYYY-MM-DD (default: 2026-12-14, date of counter audit)",
    )
    parser.add_argument(
        "--cash",
        type=float,
        default=DEFAULT_WEEKLY_CASH_INR,
        help=f"Weekly cash budget in INR for supplier payments (default: {int(DEFAULT_WEEKLY_CASH_INR)})",
    )
    parser.add_argument(
        "--urgent-days",
        type=int,
        default=URGENT_RETURN_DAYS,
        help=f"Days threshold for RETURN_NOW vs RETURN_BEFORE (default: {URGENT_RETURN_DAYS})",
    )
    parser.add_argument(
        "--min-strips",
        type=int,
        default=MIN_RETURN_STRIPS,
        help=f"Minimum full strips required to schedule a return (default: {MIN_RETURN_STRIPS})",
    )
    parser.add_argument(
        "--low-days",
        type=int,
        default=LOW_STOCK_DAYS,
        help=f"Days of stock cover threshold for RUNNING_LOW (default: {LOW_STOCK_DAYS})",
    )
    args = parser.parse_args()

    today = parse_date(args.today, 0, "--today")
    if today is None:
        print("[ERROR] Invalid --today date. Use YYYY-MM-DD.", file=sys.stderr)
        sys.exit(1)

    try:
        with open(args.csv, mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except FileNotFoundError:
        print(f"[ERROR] File not found: {args.csv}", file=sys.stderr)
        sys.exit(1)

    assessments = []
    for idx, row in enumerate(rows, start=2):
        res = assess_batch(row, idx, today, args.urgent_days, args.min_strips, args.low_days)
        if res:
            assessments.append(res)

    quarantine = [a for a in assessments if a["status"] == "EXPIRED_QUARANTINE"]
    returns = [a for a in assessments if a["status"] in ("RETURN_NOW", "RETURN_BEFORE")]
    returns.sort(key=lambda x: (x["days_to_return"], -x["return_qty"]))

    push_counter = [a for a in assessments if a["status"] == "PUSH_COUNTER"]
    push_counter.sort(key=lambda x: (x["days_to_expiry"], -x["stuck"]))

    running_low = [a for a in assessments if a["status"] == "RUNNING_LOW"]
    running_low.sort(key=lambda x: x["days_cover"])

    suppliers_with_returns = {r["supplier"] for r in returns}
    ranked_bills = rank_supplier_bills(
        rows, today, suppliers_with_returns, OVER_LIMIT_WEIGHT, PENDING_RETURN_WEIGHT
    )

    print("=" * 80)
    print("NEW CHANDRA MEDICAL (PHUSRO) — WEEKLY CREDIT & EXPIRY ACTION SHEET")
    print(f"Audit Date: {today.isoformat()} | Weekly Cash Budget: Rs {args.cash:,.0f}")
    print("=" * 80)

    if quarantine:
        print("\n[0] EXPIRED — MOVE TO 'NOT FOR SALE' CARTON IMMEDIATELY (Drugs Rules 65(17))")
        for item in quarantine:
            print(f"  - {item['product']} ({item['batch_no']}) [{item['supplier']}]: {item['qty']} strips expired on {item['return_by']}")

    print("\n[1] RETURN TO DISTRIBUTOR (Full strips only — credit note takes ~60 days)")
    if not returns:
        print("  None.")
    else:
        for item in returns:
            cut_note = (
                f" | cut piece {item['cut_piece']:.1f} CANNOT be returned (sell first)"
                if item["cut_piece"] > 0
                else ""
            )
            print(
                f"  - [{item['status']}] {item['product']} ({item['batch_no']}) -> {item['supplier']}: "
                f"Return {item['return_qty']} full strips by {item['return_by']} ({item['days_to_return']}d left)"
                f"{cut_note}"
            )

    print("\n[2] PUSH AT COUNTER (Too few strips to return or return window closed)")
    if not push_counter:
        print("  None.")
    else:
        for item in push_counter:
            reason = (
                "return window closed"
                if item["days_to_return"] < 0
                else f"only {item['return_qty']} full strip(s) extra"
            )
            cut_note = f", cut piece {item['cut_piece']:.1f} sell first" if item["cut_piece"] > 0 else ""
            print(
                f"  - {item['product']} ({item['batch_no']}) [{item['supplier']}]: "
                f"~{item['stuck']} strips at risk before {item['return_by']} ({reason}{cut_note})"
            )

    print("\n[3] PAY FIRST THIS WEEK (Ranked by overdue days + credit limit + pending return)")
    remaining_cash = args.cash
    for bill in ranked_bills:
        if not bill["known"]:
            missing_list = ", ".join(bill["missing_batches"])
            print(
                f"  - {bill['supplier']}: ASK MANOJ (khata bill amount/due date blank for {missing_list})"
            )
            continue

        tags = []
        if bill["days_overdue"] > 0:
            tags.append(f"{bill['days_overdue']}d overdue")
        else:
            tags.append(f"due in {-bill['days_overdue']}d")
        if bill["over_limit"]:
            tags.append(f"OVER LIMIT (limit Rs {bill['credit_limit']:,.0f})")
        if bill["has_return"]:
            tags.append("return pending")

        due_amt = bill["outstanding"]
        if remaining_cash >= due_amt:
            action = f"PAY FULL Rs {due_amt:,.0f}"
            remaining_cash -= due_amt
        elif remaining_cash > 0:
            action = f"PART-PAY Rs {remaining_cash:,.0f} of Rs {due_amt:,.0f}"
            remaining_cash = 0.0
        else:
            action = f"HOLD (out of weekly cash; owed Rs {due_amt:,.0f})"

        extra_missing = (
            f" [+ ask Manoj about blank rows: {', '.join(bill['missing_batches'])}]"
            if bill["missing_batches"]
            else ""
        )
        print(
            f"  - {bill['supplier']} [Score {bill['score']}]: {action} "
            f"| {', '.join(tags)}{extra_missing}"
        )
    print(f"  Remaining cash after allocation: Rs {remaining_cash:,.0f}")

    print(f"\n[4] RUNNING LOW (< {args.low_days} days of stock left — check before reordering)")
    if not running_low:
        print("  None.")
    else:
        for item in running_low:
            print(
                f"  - {item['product']} ({item['batch_no']}) [{item['supplier']}]: "
                f"{item['qty']} strips left (~{item['days_cover']} days at {item['weekly_demand']:.0f}/wk)"
            )

    print("=" * 80)


if __name__ == "__main__":
    main()