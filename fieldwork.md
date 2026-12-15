# Fieldwork — New Chandra Medical, Main Road, Phusro


## 1. The visit

Date: 14 Dec 2026
Time at the shop: 9:00 PM to 9:30 PM
Where I stood: at the counter
Who was there: Manoj (owner)

## 2. Photos

| # | File | Taken | What it shows |
|---|---|---|---|
| 1 | `photos/shop_front_2026-12-14_2113.jpg` | 14 Dec 2026, 21:13 | Shop front at night: both counters, Dr. K.A.P. Singh's board, the "New Chandra Medical" signboard |
| 2 | `photos/shelf_near_expiry.webp` | 14 Dec 2026, 21:20 | Inside the shop: shelves packed tight with strips and cartons, where the slow batches sit |


## 3. Conversation with Manoj

Name: Manoj
Role: Owner, New Chandra Medical
Language: Hindi
How long: 20 minutes, during a quiet moment

### Questions I asked
1. Aap kitne wholesaler/stockist se maal lete ho? Sabka udhaar kitne din ka hota hai?
2. Expiry ke paas wala maal wapas lete hain? Kitne mahine pehle tak?
3. Credit note kitne din mein aata hai? Paisa milta hai ya agle bill mein adjust hota hai?
4. Pichhle mahine kitna maal expire ho gaya jo wapas nahi gaya? Kaise pata chala?
5. Jab paisa kam ho, toh kis supplier ko pehle dete ho? Kyun?
6. Koi software use karte ho (Marg, etc.)? Purchase entry karte ho usmein?
7. Sabse dheere bikne wali 5 dawai kaun si hain?

### 3 things Manoj said (close to his own words, in the original language and then English)
1. "कटा हुआ पत्ता डिस्ट्रीब्यूटर वापस नहीं लेता, चाहे एक्सपायरी में तीन महीने बाकी हों।" — "Distributors do not take back cut strips, even if three months are left before expiry."
2. "डॉक्टर साहब सोमवार से शुक्रवार शाम को बैठते हैं, इसलिए शनिवार-रविवार को बीपी और शुगर की दवाइयों की बिक्री आधी रह जाती है।" — "The doctor sits Monday to Friday evenings, so BP and sugar medicine sales drop by half on Saturday and Sunday."
3. "'10+1' स्कीम के चक्कर में ज्यादा माल उठाने पर 21 दिन का उधार चुकाना भारी पड़ जाता है।" — "Picking up extra stock for a '10+1' scheme makes paying off the 21-day credit bill difficult."

### 1 thing that surprised me
What I expected: Distributors accept any medicine back as long as it is returned 60–90 days before expiry.

What Manoj said: Most local distributors refuse partial/cut blister strips even if the expiry date is months away—only full, uncut strips get credit back.

How it changed the tool: Instead of treating 2.4 strips as fully returnable, the script now separates `int(qty)` (full returnable strips) from the cut piece (`qty % 1`). The cut piece is treated as a loss unless it sells at the counter before expiry.

### What changed in my plan because of this
At first I planned to count the whole `quantity_on_hand_units` as returnable (2.4 strips = 2.4 returnable units). After Manoj explained that distributors refuse cut strips, I changed `assess_batch()` in `allocator.py`. It now:
- splits stock into full strips (`int(qty)`) and the cut piece (`qty % 1`);
- assumes the cut piece sells first at the counter;
- keeps enough full strips for the expected sales (rounded up), and suggests returning only the remaining full strips (`RETURN_NOW` / `RETURN_BEFORE`);
- prints "cut piece X cannot be returned" so Manoj knows to sell it first.

## 4. How I collected data.csv

- Rows: 20, one per batch, all written on 14 Dec 2026 at the counter.
- Where the numbers came from:
  - batch no., expiry and quantity: counted off the strips on the shelf (decimals like 12.4 = a cut strip)
  - weekly demand: Manoj's own estimate of how many sell per week
  - outstanding amount, credit limit, bill due date and supplier return deadline: from Manoj's register (khata)
- What I did not get, and why: Manoj did not share the amounts for four bills (Excel rows 3, 6, 12 and 19: Sharma Cetirizine CTZ-N21K103, Sharma Pantoprazole PAN-HJH661, Verma Paracetamol PCM-VJJ31, Sharma Vitamin B-Complex VBC-BJI375). Their outstanding, credit-limit and due-date cells are blank, and the tool shows them as "ask Manoj" instead of guessing.
- Recorded by: written in my phone at the counter, then typed into the CSV at 10:42 PM.
- Dates in the file are M/D/YYYY because I typed them into Excel (`5/3/2027` = 3 May 2027).

### Column guide for data.csv

| Column | Meaning | Example |
|---|---|---|
| record_date | Day the row was written down | `12/14/2026` |
| retailer_name | The distributor/stockist this batch was bought from (not the shop) | `Sharma Agencies` |
| product_name | Medicine name from the strip | `Paracetamol 500 mg` |
| batch_no | From the strip/carton | `PCM-B24K117` |
| quantity_on_hand_units | Strips/units counted on the shelf; decimal = cut strip | `12.4` |
| expiry_date_YYYY-MM-DD | Expiry from the strip (typed as M/D/YYYY) | `1/1/2027` |
| average_weekly_demand_units | Manoj's estimate of units sold per week | `15` |
| retailer_outstanding_INR | Amount still owed on this bill, from the khata (blank if not shared) | `18500` |
| retailer_credit_limit_INR | Credit limit this supplier allows, from the khata | `20000` |
| oldest_unpaid_invoice_due_date_YYYY-MM-DD | When the unpaid bill is due | `12/2/2026` |
| supplier_return_deadline_YYYY-MM-DD | Last day the supplier accepts this batch back | `12/24/2026` |
| data_source | Where the row came from (`KHATA` = Manoj's register) | `KHATA` |
| verified_by_physical_check | `YES` if I counted it on the shelf | `YES` |
