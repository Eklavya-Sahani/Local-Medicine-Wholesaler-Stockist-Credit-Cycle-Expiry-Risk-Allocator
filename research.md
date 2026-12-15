# Credit-Cycle & Expiry-Risk Allocator — New Chandra Medical

Place: New Chandra Medical (न्यू चन्द्रा मेडिकल), Main Road, Phusro, near the old BDO office
Person: Manoj, owner
Date: 14 December 2026
Observed: 14 Dec 2026, about 21:13. The shop was open late. It has a medicine counter and a doctor's chamber next to it (Dr. K.A.P. Singh, Mon–Fri, 4:30–6:30 pm). The shelves are packed tight with strips and cartons.


## 1. The problem in 5 lines

1. Manoj buys medicines on credit from several local wholesalers/stockists, and each one wants payment on a different date.
2. Some of the same stock sells slowly and gets close to expiry while it sits on the shelf. A supplier will only take a strip back for a credit note while there is still time left before expiry.
3. Money is limited each week, so he has to choose which bill to pay first. He also has to choose which slow batch to return, which to push at the counter, and which to just hold.
4. Right now those choices come from memory and from whichever salesman is standing in the shop. A batch gets noticed only after its return window has closed.
5. Each missed return is lost money (the purchase price of stock he can no longer sell or return). Each late payment can cost him his credit line or a supplier's scheme.

The tool: each week it reads a small sheet of his bills and his slow or near-expiry batches. It gives back one short list: "pay these bills first", "return these batches before date X", "push these at the counter".


## 2. Existing solutions and why they don't fit Manoj

### a) Pharmacy ERP software (Marg ERP, GoFrugal)
Marg ERP tracks stock batch by batch with expiry dates. It also has a Breakage/Expiry ("Brk/Exp") return challan for sending damaged or expired goods back to the supplier, and it sells itself on "zero expiry loss". GoFrugal has a similar expiry-return module.

Why it doesn't fit:
- These tools only work if every purchase bill is entered, batch by batch, every day. A one-man counter at 9 pm doesn't do that.
- They answer "what is expiring?" They don't answer "with ₹X this week, which bill do I pay and which batch do I return first?" Expiry and supplier credit live in separate screens and reports, and nothing ranks them together.
- They cost money, need a PC, and take time to learn. Marg's basic single-user licence is listed at about ₹8,100 one-time. For a doubt he has a few times a month, that's a lot.

### b) The notebook/khata plus the supplier's salesman
This is the usual way it works now. Due dates sit in a register or in the supplier's WhatsApp messages. The salesman reminds him about payments, and returns get sorted out when the salesman comes by.

Why it doesn't fit:
- The salesman reminds him about money owed to the salesman. Nobody reminds Manoj about his own return deadlines, which are the ones that protect his money.
- Each supplier's terms are separate, so he never sees them side by side. The supplier who shouts loudest gets paid first, even when another bill or a near-expiry return matters more.
- A notebook can't tell him "this batch sells about 2 strips a month and 14 are left with 3 months to go. Return it now."


## 3. Two sources I actually read

> Read both of these yourself before committing. The panel may ask about them on the call.

Source 1 — AIOCD letter to pharma distribution heads, "Issues causing concerns to trade members" (Ref APH/AIOCD/16/2021, 20 Jan 2021)
https://medicaldialogues.in/pdf_upload/issues-causing-concerns-to-trade-members-146429.pdf
- The national chemists' body asks companies to settle expiry and breakage claims the same way everywhere, with credit notes issued within 60 days of receiving the returned goods.
- It also says big shipper packs of 20–50 units cause expiry, and asks for smaller packs. That's the same "bought too much of a slow item" problem.
- For me this means a return doesn't pay out straight away. The credit note can take up to 2 months, so the tool has to treat a return as delayed money, not cash in hand.

Source 2 — OkCredit, "Medical Store Rules in India: Do's and Don'ts for Owners" (2026)
https://okcredit.in/blog/dos-and-donts-for-medical-store-owners/
- Under Drugs Rules 65(17), keeping expired stock on a saleable shelf is itself a violation. Stock waiting to be returned has to sit separately, in cartons marked "Not for sale".
- It says return windows and credit-note terms differ by distributor, so get them in writing, and do a near-expiry sweep on a fixed date each month.
- It also points out that slow stock is really paid for with distributor credit, and that bill comes due whether the strip sells or not. That's the exact link my tool makes between credit and expiry.

Also skimmed (not counted as the two): GoFrugal's pharmacy expiry-management blog and Marg ERP's Brk/Exp help pages, used for section 2a.


## 4. What the tool does (first version)

Input: `data.csv`. Each row is one batch on the shelf plus the bill it came on, written down with Manoj on 14 Dec 2026 (see fieldwork.md). Counts are from the shelf, weekly demand is Manoj's estimate, and amounts and deadlines are from his khata.

For every batch:
- `days_to_expiry = expiry − today`
- `will_sell = weekly_demand ÷ 7 × days_to_expiry` (Manoj's own "kitna bikta hai" estimate)
- `stuck = max(0, qty − will_sell)`, which is what will still be on the shelf at expiry
- `full_strips = int(qty)`, `cut_piece = qty % 1`. Distributors refuse cut strips, so only full strips can go back.
- `return_qty = full_strips − ceil(will_sell − cut_piece)`. The cut piece sells first, and the strips kept are rounded up so he doesn't run short.
- `return_by = supplier return deadline`, or the expiry date if the khata deadline is later than expiry

For every bill:
- `days_overdue = today − due_date`
- `score = days_overdue + 30 if over credit limit + 45 if a return is pending with that supplier`

Output: a list that fits on one screen.
1. Return now / return before: batches with at least 2 full strips stuck. NOW if the window closes within 14 days.
2. Push at counter: leftovers too small to return, or batches whose return window has already closed
3. Pay first: bills in score order, paid with this week's cash (default ₹50,000) until it runs out. Bills with no amount in the khata show "ask Manoj".
4. Running low: batches with less than 7 days of stock left

The thresholds (14 days, 2 strips, 7 days, the score weights) are constants at the top of `allocator.py` and can also be set from the command line.

Changed from the first plan: I planned to rank returns by `risk_rs = stuck × purchase_rate` with a ₹200 cut-off. The sheet has no purchase rate (PTR), so the tool counts strips instead of rupees. A credit note can take up to 60 days (AIOCD letter), so returns are not counted as cash for this week.

What it should not be trusted for: anything involving actual dispensing or patient safety. It also doesn't predict demand beyond Manoj's own estimate, and it misses the weekend drop in BP and sugar medicines when the doctor isn't sitting.
