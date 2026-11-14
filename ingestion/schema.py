"""Raw-layer tables in Neon.

raw_hubspot mirrors HubSpot's objects and internal property names (lower-cased for Postgres),
raw_sheets holds the spreadsheet-style quotas and commits, and sim holds the simulator's saved
state. Every raw table gets a `_synced_at` column, as sync tools like Fivetran and Airbyte add.
"""

ACTIVITY_COMMON = """
    hs_object_id        bigint primary key,
    hs_timestamp        timestamptz,
    hubspot_owner_id    bigint,
    deal_id             bigint,
    contact_id          bigint,
    hs_createdate       timestamptz,
    hs_lastmodifieddate timestamptz,"""

TABLES: dict[str, str] = {
    "raw_hubspot.owners": """
        id          bigint primary key,
        firstname   text,
        lastname    text,
        email       text,
        teams       text,
        archived    boolean,
        createdat   timestamptz,
        updatedat   timestamptz""",
    "raw_hubspot.pipeline_stages": """
        pipeline_id     text,
        pipeline_label  text,
        stage_id        text,
        label           text,
        display_order   int,
        probability     numeric,
        is_closed       boolean,
        primary key (pipeline_id, stage_id)""",
    "raw_hubspot.companies": """
        hs_object_id        bigint primary key,
        name                text,
        domain              text,
        industry            text,
        numberofemployees   int,
        annualrevenue       numeric,
        city                text,
        state               text,
        createdate          timestamptz,
        hubspot_owner_id    bigint,
        hs_lastmodifieddate timestamptz""",
    "raw_hubspot.contacts": """
        hs_object_id        bigint primary key,
        firstname           text,
        lastname            text,
        email               text,
        jobtitle            text,
        hs_buying_role      text,
        associatedcompanyid bigint,
        createdate          timestamptz,
        hs_lastmodifieddate timestamptz""",
    "raw_hubspot.deals": """
        hs_object_id        bigint primary key,
        dealname            text,
        pipeline            text,
        dealstage           text,
        amount              numeric,
        createdate          timestamptz,
        closedate           timestamptz,
        hubspot_owner_id    bigint,
        dealtype            text,
        hs_next_step        text,
        hs_analytics_source text,
        product_line        text,
        closed_lost_reason  text,
        hs_lastmodifieddate timestamptz""",
    "raw_hubspot.deal_company": """
        from_id bigint,
        to_id   bigint,
        primary key (from_id, to_id)""",
    "raw_hubspot.deal_contact": """
        from_id bigint,
        to_id   bigint,
        primary key (from_id, to_id)""",
    "raw_hubspot.emails": ACTIVITY_COMMON
    + """
        hs_email_subject    text,
        hs_email_direction  text,
        hs_email_status     text""",
    "raw_hubspot.calls": ACTIVITY_COMMON
    + """
        hs_call_title       text,
        hs_call_direction   text,
        hs_call_duration    bigint,
        hs_call_disposition text""",
    "raw_hubspot.meetings": ACTIVITY_COMMON
    + """
        hs_meeting_title      text,
        hs_meeting_start_time timestamptz,
        hs_meeting_end_time   timestamptz,
        hs_meeting_outcome    text""",
    "raw_hubspot.notes": ACTIVITY_COMMON
    + """
        hs_note_body text""",
    "raw_hubspot.tasks": ACTIVITY_COMMON
    + """
        hs_task_subject  text,
        hs_task_status   text,
        hs_task_priority text,
        hs_task_type     text""",
    "raw_hubspot.deal_property_history": """
        deal_id   bigint,
        property  text,
        value     text,
        timestamp timestamptz,
        source    text,
        primary key (deal_id, property, timestamp)""",
    "raw_sheets.quotas": """
        owner_id     bigint,
        quarter      text,
        quota_amount numeric,
        updated_at   timestamptz,
        primary key (owner_id, quarter)""",
    "raw_sheets.rep_commits": """
        owner_id         bigint,
        week_of          date,
        quarter          text,
        commit_amount    numeric,
        best_case_amount numeric,
        updated_at       timestamptz,
        primary key (owner_id, week_of)""",
}

# simulator table name -> warehouse table
TARGET = {t.split(".")[1]: t for t in TABLES}

SIM_DDL = """
create schema if not exists sim;
create table if not exists sim.state (
    through_date date primary key,      -- last simulated day (a Sunday)
    engine_state bytea not null,        -- compressed simulator state: open deals and hidden traits
    created_at   timestamptz not null default now()
);
create table if not exists sim.runs (
    run_id       bigserial primary key,
    kind         text not null,          -- backfill | weekly
    from_date    date,
    through_date date not null,
    row_counts   jsonb,
    created_at   timestamptz not null default now()
);
"""


def columns(table: str) -> list[str]:
    cols = []
    for line in TABLES[table].strip().splitlines():
        line = line.strip().rstrip(",")
        if line and not line.startswith("primary key"):
            cols.append(line.split()[0])
    return cols


def primary_key(table: str) -> list[str]:
    body = TABLES[table]
    if "primary key (" in body:
        inside = body.split("primary key (")[1].split(")")[0]
        return [c.strip() for c in inside.split(",")]
    for line in body.strip().splitlines():
        if "primary key" in line:
            return [line.strip().split()[0]]
    raise ValueError(table)


def create_statements() -> list[str]:
    out = ["create schema if not exists raw_hubspot", "create schema if not exists raw_sheets"]
    for name, body in TABLES.items():
        out.append(
            f"create table if not exists {name} ({body},\n        _synced_at timestamptz not null default now())"
        )
    out.append(SIM_DDL)
    return out
