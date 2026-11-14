{{ config(post_hook="create index if not exists ix_deal_snapshots_week on {{ this }} (snapshot_week)") }}
/*
Weekly point-in-time snapshots of every open deal: the model's training and scoring table.

Each row describes a deal as the CRM showed it at the start of Monday `snapshot_week`
(everything recorded through the previous Sunday). Features only use data logged before that
moment - property history for stage, amount, close date, owner and next step, and activities by
the time they were logged - so training never sees the future.

The label (outcome) is the deal's eventual result relative to the snapshot's quarter:
won_this_quarter, won_later or lost. It stays null while the deal is still open.
*/
with as_of as (
    select as_of_date from {{ ref('int_data_as_of') }}
),
deals as (
    select * from {{ ref('fct_deals') }}
)
select
    o.snapshot_week,
    o.deal_id,
    {{ quarter_label('o.snapshot_week') }} as snapshot_quarter,
    date_trunc('quarter', o.snapshot_week)::date as quarter_start,
    (date_trunc('quarter', o.snapshot_week) + interval '3 month - 1 day')::date as quarter_end,
    ((date_trunc('quarter', o.snapshot_week) + interval '3 month - 1 day')::date - o.snapshot_week) as days_left_in_quarter,
    o.snapshot_week = date_trunc('week', x.as_of_date + 1)::date as is_current_week,

    -- what the CRM showed at the snapshot
    o.stage_id,
    s.stage_order,
    s.crm_probability,
    round(extract(epoch from o.snapshot_at - o.stage_entered_at) / 86400.0, 1) as days_in_stage,
    o.snapshot_week - d.created_date as deal_age_days,
    h.amount,
    h.close_date,
    h.close_date - o.snapshot_week as days_to_close_date,
    h.close_date < o.snapshot_week as close_date_past,
    h.close_date <= (date_trunc('quarter', o.snapshot_week) + interval '3 month - 1 day')::date as close_date_this_quarter,
    h.owner_id,
    h.has_next_step,
    h.close_date_changes,
    h.close_date_pushes,
    h.amount_changes,
    h.stage_changes,
    a.activities_total,
    a.activities_14d,
    a.activities_30d,
    a.meetings_30d,
    a.inbound_emails_30d,
    a.outbound_emails_30d,
    a.contacts_engaged,
    coalesce(a.decision_maker_engaged, false) as decision_maker_engaged,
    (o.snapshot_week - coalesce(a.last_activity_at, d.created_at)::date) as days_since_activity,

    -- fixed deal attributes
    d.segment,
    d.industry,
    d.lead_source,
    d.product_line,
    d.is_existing_customer,
    d.team,

    -- label: eventual outcome relative to the snapshot quarter (null while still open)
    case
        when not d.is_closed then null
        when d.is_won and d.close_date <= (date_trunc('quarter', o.snapshot_week) + interval '3 month - 1 day')::date then 'won_this_quarter'
        when d.is_won then 'won_later'
        else 'lost'
    end as outcome,
    d.closed_at as outcome_known_at,
    case when d.is_won then d.amount end as won_amount
from {{ ref('int_snapshot_open_deals') }} o
cross join as_of x
join deals d on d.deal_id = o.deal_id
join {{ ref('stg_hubspot__pipeline_stages') }} s on s.stage_id = o.stage_id
join {{ ref('int_snapshot_history') }} h on h.snapshot_week = o.snapshot_week and h.deal_id = o.deal_id
join {{ ref('int_snapshot_activity') }} a on a.snapshot_week = o.snapshot_week and a.deal_id = o.deal_id
