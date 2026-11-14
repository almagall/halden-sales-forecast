"""Model settings in one place."""

CLASSES = ["won_this_quarter", "won_later", "lost"]

NUMERIC = [
    "days_in_stage",
    "deal_age_days",
    "log_amount",
    "days_to_close_date",
    "days_left_in_quarter",
    "close_date_pushes",
    "amount_changes",
    "activities_14d",
    "activities_30d",
    "meetings_30d",
    "inbound_emails_30d",
    "outbound_emails_30d",
    "contacts_engaged",
    "days_since_activity",
    "rep_win_rate",
    "rep_stage_pass_rate",
]
BOOLEAN = [
    "close_date_past",
    "close_date_this_quarter",
    "has_next_step",
    "decision_maker_engaged",
    "is_existing_customer",
]
CATEGORIES = {
    "stage_id": ["qualified", "discovery", "proposal", "negotiation"],
    "segment": ["SMB", "Mid-market", "Enterprise"],
    "lead_source": ["Referral", "Inbound web", "Outbound", "Paid social"],
    "product_line": ["Equipment purchase", "Equipment lease", "Service contract", "Retrofit / upgrade"],
}

# Rep rates are blended with the team rate as if the team had this many extra deals for the rep,
# so a rep with little history isn't judged on a handful of deals.
REP_BLEND_DEALS = 30

# Score bands on the chance of winning this quarter
BANDS = [(0.0, "Low"), (0.355, "Fair"), (0.745, "High")]  # Low 0-35, Fair 36-74, High 75+

# Forecast simulation
SIMULATIONS = 10_000
QUARTER_EFFECT_SD = 0.30  # shared logit shock per simulated quarter (deals aren't independent)

# Registry and promotion
EXPERIMENT = "halden-outcome-model"
MODEL_NAME = "halden-outcome-model"
PROMOTE_MIN_BRIER_GAIN = 0.02  # challenger must beat production's Brier score by 2%
PROMOTE_ECE_TOLERANCE = 0.005  # and be no worse calibrated (expected calibration error)

# Week of the quarter used for the headline forecast-accuracy comparison
HEADLINE_WEEK = 6
