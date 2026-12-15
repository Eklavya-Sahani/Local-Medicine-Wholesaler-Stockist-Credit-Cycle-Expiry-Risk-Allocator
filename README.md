# Credit-Cycle & Expiry-Risk Allocator

- Shop: New Chandra Medical (न्यू चन्द्रा मेडिकल), Main Road, Phusro (near old BDO office)
- Built for: Manoj (Owner, New Chandra Medical)
- Fieldwork & Audit Date: 14 December 2026
- Demo Video (3-min walkthrough): `https://drive.google.com/file/d/17xbr4ZYTcL_44vwyqzcZbpegX7KWjfJ-/view?usp=drivesdk`

## What this solves

Manoj buys medicines on credit from five local wholesalers/stockists (`Sharma Agencies`, `Das Agencies`, `Krishna Agencies`, `Verma Agencies`, `Sonu Agencies`), each with different due dates and credit limits. At the same time, slow-moving batches sit on tight shelves and lose return eligibility if not sent back before the distributor's return deadline.

`allocator.py` reads Manoj's shelf counts and *khata* credit entries (`data.csv`) and prints a single-screen weekly action plan:
1. Return to Distributor (`RETURN_NOW` / `RETURN_BEFORE`): Counts only full uncut strips (`int(qty)`), since local distributors reject cut blister strips even months before expiry.
2. Push at Counter: Batches whose return window has closed or whose leftover quantity is below the minimum return threshold (`2` full strips).
3. Pay First This Week: Ranks suppliers using `days_overdue + 30 (if over credit limit) + 45 (if a return is pending with that supplier)` and allocates the weekly cash budget (default `₹50,000`). Rows left blank in the khata show `ask Manoj` instead of guessing.
4. Running Low: Batches with fewer than `7` days of stock cover left.

## How to run

Requires Python 3.8+ (uses only standard library modules—no `pip install` needed).

```bash
# Run with the 14 Dec 2026 counter audit defaults (Rs 50,000 weekly cash)
python allocator.py

# Run with custom weekly cash budget or thresholds
python allocator.py --cash 35000 --urgent-days 10 --min-strips 3 --today 2026-12-14