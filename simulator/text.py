"""Names, places and text snippets used to make records look like a real HubSpot account."""

GEOGRAPHY = {
    "East": {
        "NY": ["Buffalo", "Rochester", "Albany"],
        "NJ": ["Newark", "Edison", "Secaucus"],
        "PA": ["Allentown", "Harrisburg", "Pittsburgh"],
        "MA": ["Worcester", "Springfield"],
        "CT": ["Hartford", "New Haven"],
        "NC": ["Charlotte", "Greensboro", "Raleigh"],
        "GA": ["Atlanta", "Savannah", "Macon"],
        "FL": ["Jacksonville", "Orlando", "Lakeland"],
        "OH": ["Columbus", "Cincinnati", "Dayton"],
        "MI": ["Detroit", "Grand Rapids"],
        "VA": ["Richmond", "Norfolk"],
        "TN": ["Memphis", "Nashville"],
        "SC": ["Greenville", "Columbia"],
        "MD": ["Baltimore", "Hagerstown"],
        "IN": ["Indianapolis", "Fort Wayne"],
    },
    "West": {
        "CA": ["Ontario", "Fresno", "Stockton", "Riverside"],
        "WA": ["Kent", "Tacoma", "Spokane"],
        "OR": ["Portland", "Salem"],
        "AZ": ["Phoenix", "Tucson"],
        "NV": ["Reno", "Las Vegas"],
        "CO": ["Denver", "Aurora"],
        "UT": ["Salt Lake City", "Ogden"],
        "TX": ["Dallas", "Houston", "Laredo"],
        "ID": ["Boise"],
        "NM": ["Albuquerque"],
    },
}

# HubSpot industry enum values
INDUSTRIES = {
    "LOGISTICS_AND_SUPPLY_CHAIN": (0.30, ["Logistics", "Freight", "Distribution", "Fulfillment", "Supply"]),
    "WAREHOUSING": (0.18, ["Warehousing", "Cold Storage", "Storage"]),
    "FOOD_BEVERAGES": (0.17, ["Foods", "Beverage", "Bottling", "Provisions"]),
    "MACHINERY": (0.15, ["Manufacturing", "Industries", "Machine Works", "Fabrication"]),
    "WHOLESALE": (0.12, ["Wholesale", "Supply Co.", "Trading"]),
    "PACKAGING_AND_CONTAINERS": (0.08, ["Packaging", "Containers", "Paper Products"]),
}

ROLES = {
    "DECISION_MAKER": ["VP Operations", "Director of Operations", "Plant Manager", "COO", "General Manager"],
    "BUDGET_HOLDER": ["CFO", "Controller", "Finance Director"],
    "CHAMPION": ["Warehouse Manager", "Operations Manager", "Maintenance Manager"],
    "INFLUENCER": ["Safety Manager", "Procurement Manager", "Facilities Manager"],
    "END_USER": ["Shift Supervisor", "Fleet Coordinator", "Maintenance Technician"],
}
FIRST_CONTACT_ROLES = {"CHAMPION": 0.42, "INFLUENCER": 0.28, "END_USER": 0.18, "BUDGET_HOLDER": 0.12}
LATER_CONTACT_ROLES = {"INFLUENCER": 0.35, "BUDGET_HOLDER": 0.30, "END_USER": 0.20, "CHAMPION": 0.15}

NEXT_STEPS = {
    "qualified": ["Book discovery call", "Send intro deck", "Confirm site contact", "Qualify budget and timeline"],
    "discovery": ["Schedule site walk", "Collect fleet usage data", "Demo with ops lead", "Map current dock layout"],
    "proposal": [
        "Send revised quote",
        "Review proposal with CFO",
        "Answer financing questions",
        "Confirm trade-in values",
    ],
    "negotiation": ["Confirm PO timing", "Legal review of terms", "Finalize delivery schedule", "Send final pricing"],
}

EMAIL_SUBJECTS_OUT = [
    "Following up",
    "Quote attached",
    "Site visit recap",
    "Next steps",
    "Lease options",
    "Service plan details",
    "Checking in",
    "Updated pricing",
    "Delivery timeline",
]
EMAIL_SUBJECTS_IN = [
    "RE: Following up",
    "RE: Quote attached",
    "Question on specs",
    "RE: Next steps",
    "Financing question",
    "RE: Updated pricing",
    "Can we move the call?",
]
CALL_TITLES = ["Discovery call", "Follow-up call", "Pricing discussion", "Check-in", "Intro call"]
MEETING_TITLES = ["Site walk", "Equipment demo", "Proposal review", "Kickoff", "Fleet assessment", "Contract review"]
NOTE_BODIES = [
    "Customer comparing two vendors.",
    "Ops lead likes the demo, needs CFO sign-off.",
    "Budget approved for next fiscal year.",
    "Waiting on updated usage numbers.",
    "Asked about lease vs buy.",
    "Concerned about delivery lead time.",
    "Strong interest, wants references.",
]
TASK_SUBJECTS = ["Call back", "Send quote", "Follow up on proposal", "Prepare demo", "Update close date"]
CALL_DISPOSITIONS = {"Connected": 0.55, "Left voicemail": 0.30, "No answer": 0.15}

COMPANY_WORDS = [
    "North",
    "Summit",
    "Granite",
    "Harbor",
    "Prairie",
    "Keystone",
    "Pioneer",
    "Atlas",
    "Cedar",
    "Ironwood",
    "Bayline",
    "Redline",
    "Bluewater",
    "Crestview",
    "Lakeshore",
    "Frontier",
    "Riverbend",
    "Silverline",
    "Union",
    "Heritage",
    "Midstate",
    "Tri-County",
    "Coastal",
    "Highland",
    "Valley",
]
