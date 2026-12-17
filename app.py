"""
Saath - Digital Committees that Build Credit
=============================================
Educational prototype for Assignment 4 (Financial Innovation and Technology).

Fintech model: Peer-to-peer (P2P) lending.
A "committee" (ROSCA) is a group of people who each pay a fixed amount every
month; each month one member receives the whole pot. Members who receive the
pot early are effectively taking an interest-free loan from the members who
receive it later. Saath digitises this with:
  1. Escrow through a licensed partner (the platform never holds the money),
  2. A Default Protection Pool that keeps payouts whole if someone misses,
  3. A Trust Score that decides who may take the early (loan-like) slots,
  4. A Credit Passport that lets good savers show their record to lenders.

All data in this app is simulated. No real personal data is used.
"""

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Page setup and constants
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Saath | Digital Committees", page_icon="🤝", layout="wide")

PLATFORM_NAME = "Saath"
TAGLINE = "Digital committees that keep your money safe and build your credit."
SCORE_MIN, SCORE_MAX = 300, 900
SAMPLE_DATA_PATH = "data/sample_members.csv"
REQUIRED_COLUMNS = [
    "member_id", "city", "monthly_contribution", "months_on_platform",
    "on_time_payments", "late_payments", "missed_payments",
    "committees_completed", "kyc_verified",
]

DISCLAIMER = (
    "⚠️ **Educational prototype only.** Saath is a student project for a university "
    "assignment. It is not a real financial service, it does not hold money, and "
    "nothing here is financial advice. All names and figures are simulated."
)


def format_rs(amount: float) -> str:
    """Format a number as Pakistani rupees, e.g. Rs 10,000."""
    return f"Rs {amount:,.0f}"


# ---------------------------------------------------------------------------
# Core financial logic
# ---------------------------------------------------------------------------
def calculate_trust_score(on_time: int, late: int, missed: int, months_on_platform: int,
                          committees_completed: int, kyc_verified: bool) -> int:
    """
    Alternative credit score (300-900) based on saving behaviour, not bank loans.

    Weights (out of 600 points above the 300 floor):
      - Payment record   45% : share of payments made on time (late = half credit)
      - Track record     25% : completed committees (capped at 5)
      - Tenure           15% : months on the platform (capped at 24)
      - Identity         15% : verified CNIC / biometric KYC
    Each missed payment also removes a flat 40-point penalty.
    """
    total_payments = on_time + late + missed
    if total_payments == 0:
        payment_ratio = 0.5  # new user: neutral starting point
    else:
        payment_ratio = (on_time + 0.5 * late) / total_payments

    points = (
        0.45 * payment_ratio
        + 0.25 * min(committees_completed, 5) / 5
        + 0.15 * min(months_on_platform, 24) / 24
        + 0.15 * (1 if kyc_verified else 0)
    ) * (SCORE_MAX - SCORE_MIN)

    score = SCORE_MIN + points - 40 * missed
    return int(np.clip(round(score), SCORE_MIN, SCORE_MAX))


def score_tier(score: int) -> dict:
    """Map a Trust Score to a tier, which slots the member may pick, and a contribution cap."""
    if score >= 750:
        return {"tier": "Gold", "slots": "Any slot, including the first 3 (early payout)",
                "max_contribution": 50_000, "passport": True}
    if score >= 600:
        return {"tier": "Silver", "slots": "Middle or late slots",
                "max_contribution": 25_000, "passport": True}
    if score >= 450:
        return {"tier": "Bronze", "slots": "Late slots only (saver position)",
                "max_contribution": 10_000, "passport": False}
    return {"tier": "Starter", "slots": "Last slots only, small committees",
            "max_contribution": 5_000, "passport": False}


def simulate_committee(members: int, contribution: float, service_fee_pct: float,
                       pool_pct: float, default_prob_pct: float, seed: int) -> tuple:
    """
    Simulate one committee month by month.

    Each month every member owes `contribution`. On top of it they pay a service
    fee (platform revenue) and a pool contribution (held for members). If a member
    misses a payment, the Default Protection Pool covers the gap so the
    recipient still receives the full pot. Missed amounts are assumed to be
    recovered later at a 70% rate (an assumption for the prototype).

    Returns (schedule DataFrame, member position DataFrame, summary dict).
    """
    rng = np.random.default_rng(seed)
    pot = members * contribution
    pool_balance = 0.0
    rows = []
    total_shortfall_uncovered = 0.0

    for month in range(1, members + 1):
        # Who misses this month (simulated)
        missed_flags = rng.random(members) < default_prob_pct / 100
        missed_count = int(missed_flags.sum())
        payers = members - missed_count

        collected = payers * contribution
        pool_in = payers * contribution * pool_pct / 100
        fee_in = payers * contribution * service_fee_pct / 100
        shortfall = pot - collected
        pool_balance += pool_in

        covered = min(shortfall, pool_balance)
        pool_balance -= covered
        uncovered = shortfall - covered
        total_shortfall_uncovered += uncovered

        # Assume 70% of missed money is recovered and returned to the pool
        recovered = 0.7 * shortfall
        pool_balance += recovered

        rows.append({
            "Month": month,
            "Recipient": f"Member {month}",
            "Members who paid": payers,
            "Missed payments": missed_count,
            "Collected (Rs)": collected,
            "Covered by pool (Rs)": covered,
            "Payout (Rs)": pot - uncovered,
            "Platform fee (Rs)": fee_in,
            "Pool balance after (Rs)": pool_balance,
        })

    schedule = pd.DataFrame(rows)

    # Each member's position: early recipients "borrow", late recipients "lend".
    positions = []
    for slot in range(1, members + 1):
        paid_before_payout = (slot - 1) * contribution
        interest_free_credit = pot - contribution - paid_before_payout  # money received ahead of paying it
        positions.append({
            "Slot": slot,
            "Role": "Borrower (early)" if slot <= members / 2 else "Saver (late)",
            "Paid before payout (Rs)": paid_before_payout,
            "Interest-free credit received (Rs)": max(interest_free_credit, 0),
            "Months of credit": max(members - slot, 0),
        })

    summary = {
        "pot": pot,
        "total_fees": schedule["Platform fee (Rs)"].sum(),
        "total_missed": int(schedule["Missed payments"].sum()),
        "total_covered": schedule["Covered by pool (Rs)"].sum(),
        "uncovered": total_shortfall_uncovered,
        "final_pool": pool_balance,
    }
    return schedule, pd.DataFrame(positions), summary


def revenue_per_committee(members: int, contribution: float, months: int, service_fee_pct: float,
                          early_slots: int, slot_fee: float, loan_takeup_pct: float,
                          referral_fee: float, float_days: int, profit_rate_pct: float) -> dict:
    """Revenue streams for one full committee cycle (same model as the Assignment 3 report)."""
    service = members * contribution * months * service_fee_pct / 100
    slot = early_slots * slot_fee
    referral = round(members * loan_takeup_pct / 100) * referral_fee
    float_income = members * contribution * profit_rate_pct / 100 * float_days / 365 * months
    return {"Service fee": service, "Early-slot fee": slot,
            "Credit Passport referrals": referral, "Float profit on escrow": float_income}


def cost_per_committee(members: int, months: int, txn_cost: float, kyc_cost: float,
                       bureau_cost: float, ops_cost_month: float, cac: float) -> dict:
    """Main variable costs for one full committee cycle."""
    transactions = (members + 1) * months  # members pay in + one payout per month
    return {
        "Payment processing": transactions * txn_cost,
        "KYC / NADRA verification": members * kyc_cost,
        "Credit bureau reporting": members * bureau_cost,
        "Cloud, SMS and support": members * ops_cost_month * months,
        "Customer acquisition": members * cac,
    }


@st.cache_data
def load_sample_data(path: str) -> pd.DataFrame:
    """Load the simulated member file that ships with the repository."""
    return pd.read_csv(path)


def add_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Add Trust Score and tier columns to a member table."""
    df = df.copy()
    df["trust_score"] = df.apply(
        lambda r: calculate_trust_score(int(r.on_time_payments), int(r.late_payments),
                                        int(r.missed_payments), int(r.months_on_platform),
                                        int(r.committees_completed), bool(r.kyc_verified)),
        axis=1,
    )
    df["tier"] = df["trust_score"].apply(lambda s: score_tier(s)["tier"])
    return df


# ---------------------------------------------------------------------------
# Header and sidebar
# ---------------------------------------------------------------------------
st.title(f"🤝 {PLATFORM_NAME}")
st.subheader(TAGLINE)
st.markdown(
    "Saath turns the traditional Pakistani **committee** (ROSCA) into a safe digital product. "
    "Money sits with a licensed partner bank, a **Default Protection Pool** keeps every payout "
    "whole, and each on-time payment raises your **Trust Score**, which you can share with "
    "lenders as a **Credit Passport**."
)
st.info(DISCLAIMER)

with st.sidebar:
    st.header(PLATFORM_NAME)
    st.caption("Fintech model: Peer-to-peer (P2P) lending, through a rotating savings committee")
    st.markdown(
        "**How to use this prototype**\n"
        "1. *Committee Simulator*: build a committee and watch the pool absorb missed payments.\n"
        "2. *Trust Score*: see how saving behaviour becomes a credit score.\n"
        "3. *Revenue Model*: see how Saath earns money and what it costs.\n"
        "4. *Sample Data*: scores for 200 simulated members, or upload your own CSV."
    )
    st.divider()
    st.caption("Educational prototype. Not financial advice. Simulated data only.")

tab_sim, tab_score, tab_rev, tab_data = st.tabs(
    ["🔄 Committee Simulator", "⭐ Trust Score", "💰 Revenue Model", "📊 Sample Data"]
)

# ---------------------------------------------------------------------------
# Tab 1: Committee simulator
# ---------------------------------------------------------------------------
with tab_sim:
    st.header("Committee Simulator")
    st.write("Set up a committee. Each month one member receives the full pot.")

    c1, c2, c3 = st.columns(3)
    with c1:
        members = st.slider("Number of members (= months)", 4, 20, 10)
        contribution = st.number_input("Monthly contribution per member (Rs)", min_value=1_000,
                                       max_value=100_000, value=10_000, step=1_000)
    with c2:
        service_fee_pct = st.slider("Saath service fee (% of each contribution)", 0.0, 3.0, 1.0, 0.25)
        pool_pct = st.slider("Default Protection Pool (% of each contribution)", 0.0, 3.0, 1.0, 0.25)
    with c3:
        default_prob = st.slider("Chance a member misses a month (%)", 0.0, 20.0, 3.0, 0.5)
        seed = st.number_input("Simulation seed (change to rerun)", min_value=0, max_value=9999, value=42)

    schedule, positions, summary = simulate_committee(
        members, contribution, service_fee_pct, pool_pct, default_prob, int(seed)
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Monthly pot", format_rs(summary["pot"]))
    m2.metric("Missed payments", summary["total_missed"])
    m3.metric("Covered by pool", format_rs(summary["total_covered"]))
    m4.metric("Pool left at end", format_rs(summary["final_pool"]))

    if summary["uncovered"] > 0:
        st.warning(
            f"The pool ran short by {format_rs(summary['uncovered'])} in total. "
            "Raise the pool percentage or admit only higher Trust Score members."
        )
    else:
        st.success("Every recipient received the full pot. The pool covered all missed payments.")

    st.subheader("Table 1: Month-by-month schedule")
    st.dataframe(schedule.style.format({c: "{:,.0f}" for c in schedule.columns if "(Rs)" in c}),
                 width="stretch", hide_index=True)

    chart = alt.Chart(schedule).mark_line(point=True).encode(
        x=alt.X("Month:O"),
        y=alt.Y("Pool balance after (Rs):Q", title="Pool balance (Rs)"),
        tooltip=["Month", "Missed payments", "Covered by pool (Rs)", "Pool balance after (Rs)"],
    ).properties(title="Figure 1: Default Protection Pool balance over the committee", height=300)
    st.altair_chart(chart, width="stretch")

    st.subheader("Why this is P2P lending")
    st.write(
        "Members who receive the pot early get money before they have paid it in, so the later "
        "members are lending to them with no interest. That is why Saath lets only higher Trust "
        "Score members take early slots."
    )
    bar = alt.Chart(positions).mark_bar().encode(
        x=alt.X("Slot:O"),
        y=alt.Y("Interest-free credit received (Rs):Q"),
        color=alt.Color("Role:N", scale=alt.Scale(range=["#0F766E", "#CBD5E1"])),
        tooltip=list(positions.columns),
    ).properties(title="Figure 2: Interest-free credit each payout slot receives", height=300)
    st.altair_chart(bar, width="stretch")

# ---------------------------------------------------------------------------
# Tab 2: Trust score
# ---------------------------------------------------------------------------
with tab_score:
    st.header("Trust Score and Credit Passport")
    st.write("An alternative credit score built from committee behaviour, for people with no loan history.")

    c1, c2 = st.columns(2)
    with c1:
        on_time = st.number_input("On-time payments", 0, 200, 18)
        late = st.number_input("Late payments (paid within grace period)", 0, 200, 2)
        missed = st.number_input("Missed payments", 0, 200, 0)
    with c2:
        months_on = st.slider("Months on Saath", 0, 60, 20)
        completed = st.slider("Committees completed", 0, 10, 2)
        kyc = st.checkbox("CNIC and biometric KYC verified", value=True)

    if missed + late + on_time > months_on and months_on > 0:
        st.caption("Note: more payments than months is possible if the member is in several committees.")

    score = calculate_trust_score(on_time, late, missed, months_on, completed, kyc)
    tier = score_tier(score)

    s1, s2, s3 = st.columns(3)
    s1.metric("Trust Score", f"{score} / {SCORE_MAX}")
    s2.metric("Tier", tier["tier"])
    s3.metric("Max monthly contribution", format_rs(tier["max_contribution"]))
    st.progress((score - SCORE_MIN) / (SCORE_MAX - SCORE_MIN))
    st.write(f"**Allowed payout slots:** {tier['slots']}")
    if tier["passport"]:
        st.success("Credit Passport available: with the member's consent, Saath can share this record "
                   "with partner lenders through a licensed credit bureau.")
    else:
        st.info("Keep paying on time to reach Silver (600+) and unlock the Credit Passport.")

    total = on_time + late + missed
    ratio = (on_time + 0.5 * late) / total if total else 0.5
    breakdown = pd.DataFrame({
        "Factor": ["Payment record (45%)", "Track record (25%)", "Tenure (15%)", "Identity (15%)"],
        "Points": [
            0.45 * ratio * 600,
            0.25 * min(completed, 5) / 5 * 600,
            0.15 * min(months_on, 24) / 24 * 600,
            0.15 * (1 if kyc else 0) * 600,
        ],
    })
    st.subheader("Table 2: Where the points come from")
    st.dataframe(breakdown.style.format({"Points": "{:.0f}"}), hide_index=True, width="stretch")
    st.caption(f"Score = 300 base + factor points - 40 per missed payment ({missed} missed = -{40 * missed}).")

# ---------------------------------------------------------------------------
# Tab 3: Revenue model
# ---------------------------------------------------------------------------
with tab_rev:
    st.header("Revenue Model Simulator")
    st.write("Defaults match the worked example in the Assignment 3 report (10 members, Rs 10,000, 10 months).")

    st.markdown("**Committee and revenue assumptions**")
    r1, r2, r3 = st.columns(3)
    with r1:
        rv_members = st.number_input("Members per committee", 4, 30, 10, key="rv_members")
        rv_contrib = st.number_input("Monthly contribution (Rs)", 1_000, 100_000, 10_000, 1_000, key="rv_contrib")
        rv_fee = st.slider("Service fee (%)", 0.0, 3.0, 1.0, 0.25, key="rv_fee")
    with r2:
        rv_early = st.number_input("Early slots sold", 0, 10, 3)
        rv_slot_fee = st.number_input("Early-slot fee per slot (Rs)", 0, 5_000, 300, 50)
        rv_loan = st.slider("Members who take a lender referral (%)", 0, 100, 20)
    with r3:
        rv_ref = st.number_input("Referral fee paid by lender (Rs)", 0, 10_000, 1_000, 100)
        rv_days = st.slider("Days money sits in escrow each month", 0, 15, 5)
        rv_rate = st.slider("Profit rate earned on escrow (% a year)", 0.0, 20.0, 8.0, 0.5)

    st.markdown("**Cost assumptions**")
    k1, k2, k3, k4, k5 = st.columns(5)
    txn_cost = k1.number_input("Per transaction (Rs)", 0.0, 100.0, 10.0, 1.0)
    kyc_cost = k2.number_input("KYC per member (Rs)", 0.0, 500.0, 50.0, 10.0)
    bureau_cost = k3.number_input("Bureau per member (Rs)", 0.0, 500.0, 100.0, 10.0)
    ops_cost = k4.number_input("Ops per member-month (Rs)", 0.0, 200.0, 30.0, 5.0)
    cac = k5.number_input("Acquisition per member (Rs)", 0.0, 2_000.0, 300.0, 50.0)

    n_committees = st.slider("Committees running per year (scale)", 100, 50_000, 10_000, 100)

    months = int(rv_members)  # one payout per member
    revenue = revenue_per_committee(int(rv_members), rv_contrib, months, rv_fee, int(rv_early),
                                    rv_slot_fee, rv_loan, rv_ref, rv_days, rv_rate)
    costs = cost_per_committee(int(rv_members), months, txn_cost, kyc_cost, bureau_cost, ops_cost, cac)
    total_rev, total_cost = sum(revenue.values()), sum(costs.values())
    margin = total_rev - total_cost

    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Revenue per committee", format_rs(total_rev))
    a2.metric("Cost per committee", format_rs(total_cost))
    a3.metric("Contribution margin", format_rs(margin),
              f"{(margin / total_rev * 100) if total_rev else 0:.1f}% of revenue")
    a4.metric("Revenue per member", format_rs(total_rev / rv_members))

    table = pd.DataFrame(
        [("Revenue", k, v) for k, v in revenue.items()] + [("Cost", k, v) for k, v in costs.items()],
        columns=["Type", "Item", "Amount (Rs)"],
    )
    st.subheader("Table 3: Revenue and cost per committee cycle")
    st.dataframe(table.style.format({"Amount (Rs)": "{:,.0f}"}), hide_index=True, width="stretch")

    rev_chart = alt.Chart(table).mark_bar().encode(
        x=alt.X("Amount (Rs):Q"),
        y=alt.Y("Item:N", sort="-x", title=None),
        color=alt.Color("Type:N", scale=alt.Scale(domain=["Revenue", "Cost"], range=["#0F766E", "#E11D48"])),
        tooltip=["Type", "Item", alt.Tooltip("Amount (Rs):Q", format=",.0f")],
    ).properties(title="Figure 3: Where the money comes from and goes", height=320)
    st.altair_chart(rev_chart, width="stretch")

    st.subheader(f"Annual view at {n_committees:,} committees")
    y1, y2, y3 = st.columns(3)
    y1.metric("Annual revenue", format_rs(total_rev * n_committees))
    y2.metric("Annual variable cost", format_rs(total_cost * n_committees))
    y3.metric("Annual contribution", format_rs(margin * n_committees))
    st.caption("Fixed costs (salaries, office, licences) are not included in this contribution figure.")

# ---------------------------------------------------------------------------
# Tab 4: Sample data
# ---------------------------------------------------------------------------
with tab_data:
    st.header("Sample Member Data")
    st.write("200 simulated members are loaded from `data/sample_members.csv`. "
             "You can also upload a CSV with the same columns.")

    uploaded = st.file_uploader("Upload a member CSV (optional)", type="csv")
    data = None
    if uploaded is not None:
        try:
            data = pd.read_csv(uploaded)
            missing_cols = [c for c in REQUIRED_COLUMNS if c not in data.columns]
            if missing_cols:
                st.error(f"Your file is missing these columns: {', '.join(missing_cols)}. Showing sample data instead.")
                data = None
            elif data.empty:
                st.error("Your file has no rows. Showing sample data instead.")
                data = None
        except Exception as err:  # bad file format
            st.error(f"Could not read that file ({err}). Showing sample data instead.")
            data = None

    if data is None:
        try:
            data = load_sample_data(SAMPLE_DATA_PATH)
        except FileNotFoundError:
            st.error("Sample data file not found. Make sure data/sample_members.csv is in the repository.")
            st.stop()

    scored = add_scores(data)

    d1, d2, d3 = st.columns(3)
    d1.metric("Members", len(scored))
    d2.metric("Average Trust Score", f"{scored['trust_score'].mean():.0f}")
    d3.metric("Eligible for Credit Passport",
              f"{(scored['tier'].isin(['Gold', 'Silver'])).mean() * 100:.0f}%")

    tier_order = ["Starter", "Bronze", "Silver", "Gold"]
    tier_counts = scored["tier"].value_counts().reindex(tier_order, fill_value=0).reset_index()
    tier_counts.columns = ["Tier", "Members"]
    tier_chart = alt.Chart(tier_counts).mark_bar().encode(
        x=alt.X("Tier:N", sort=tier_order), y="Members:Q",
        color=alt.Color("Tier:N", sort=tier_order,
                        scale=alt.Scale(range=["#94A3B8", "#B45309", "#64748B", "#CA8A04"]), legend=None),
        tooltip=["Tier", "Members"],
    ).properties(title="Figure 4: Members by Trust Score tier", height=300)
    st.altair_chart(tier_chart, width="stretch")

    city_filter = st.multiselect("Filter by city", sorted(scored["city"].unique()))
    view = scored[scored["city"].isin(city_filter)] if city_filter else scored
    st.subheader("Table 4: Scored members")
    st.dataframe(view.sort_values("trust_score", ascending=False), hide_index=True, width="stretch")
    st.download_button("Download scored data (CSV)", view.to_csv(index=False), "saath_scored_members.csv",
                       "text/csv")

st.divider()
st.caption(f"{PLATFORM_NAME} prototype · Built with Python and Streamlit · {DISCLAIMER.replace('**', '')}")
