# Saath – Digital Committees that Build Credit

**Educational prototype for Assignment 4, Financial Innovation and Technology.**
Not a real financial service and not financial advice. All data is simulated.

**Submitted to:** Madiha Islam

| Name | Registration no. |
|---|---|
| Bilal Butt | FA23-BAF-113 |
| Mirza Ahmad Mawa | FA23-BAF-049 |
| Ameer Hassan | FA23-BAF-099 |
| Shanoor Zaman | FA23-BAF-100 |

## Live app
https://saath-fintech.streamlit.app

## The idea
Saath turns the traditional Pakistani *committee* (ROSCA / BC) into a safe digital product.
It is built on the **peer-to-peer (P2P) lending** model: members who receive the pot early are
borrowing, interest-free, from the members who receive it later.

What Saath adds:
1. **Escrow** with a licensed partner bank or EMI, so no organiser can run away with the money.
2. **Default Protection Pool** (1% of each contribution) that keeps payouts whole when someone misses a month.
3. **Trust Score** (300–900) from saving behaviour, which decides who may take the early, loan-like slots.
4. **Credit Passport**: with consent, a good record is shared with lenders through a licensed credit bureau.

## What the app shows
| Tab | Purpose |
|---|---|
| Committee Simulator | Builds a committee, simulates missed payments and shows the pool covering them |
| Trust Score | Calculates the alternative credit score, tier and allowed slots |
| Revenue Model | Revenue and costs per committee and per year (matches the Assignment 3 report) |
| Sample Data | Scores 200 simulated members; accepts an uploaded CSV with the same columns |

## Files
- `app.py` – the Streamlit application
- `requirements.txt` – Python libraries
- `data/sample_members.csv` – simulated member data (no real people)

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```
