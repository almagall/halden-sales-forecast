-- One row per deal: current state, outcome, and the CRM-hygiene and engagement facts about it.
with deals as (select * from {{ ref('stg_hubspot__deals') }}),
as_of as (select as_of_date from {{ ref('int_data_as_of') }}),
stages as (select * from {{ ref('stg_hubspot__pipeline_stages') }}),
closed as (
    select deal_id, max(changed_at) as closed_at
    from {{ ref('stg_hubspot__deal_property_history') }}
    where property = 'dealstage' and value in ('closedwon', 'closedlost')
    group by 1
),
lost_stage as (
    select distinct on (deal_id) deal_id, from_stage as lost_at_stage
    from {{ ref('int_deal_stage_exits') }}
    where not advanced
    order by deal_id, exited_at desc
),
furthest as (
    select deal_id, max(from_stage_order) as furthest_stage_order
    from {{ ref('int_deal_stage_exits') }}
    group by 1
),
pushes as (
    select deal_id, count(*) as close_date_pushes, sum(days_pushed) as days_pushed
    from {{ ref('int_deal_close_date_pushes') }}
    group by 1
),
contacts as (
    select dc.deal_id, count(*) as contacts, bool_or(c.is_decision_maker) as has_decision_maker
    from {{ ref('stg_hubspot__deal_contacts') }} dc
    join {{ ref('stg_hubspot__contacts') }} c using (contact_id)
    group by 1
),
activity as (
    select
        deal_id,
        count(*) as activities,
        count(*) filter (where activity_type = 'Meeting') as meetings,
        count(*) filter (where activity_type = 'Email' and direction = 'Inbound') as inbound_emails,
        max(occurred_at) as last_activity_at
    from {{ ref('stg_hubspot__activities') }}
    group by 1
)
select
    d.deal_id,
    d.deal_name,
    dc.company_id,
    co.company_name,
    co.segment,
    co.industry,
    d.owner_id,
    r.rep_name,
    r.team,
    d.lead_source,
    d.lead_source_detail,
    d.product_line,
    d.is_existing_customer,
    d.stage_id,
    s.stage_name,
    s.stage_order,
    s.crm_probability,
    d.amount,
    d.created_at,
    d.created_at::date as created_date,
    {{ quarter_label('d.created_at') }} as created_quarter,
    d.close_date,
    d.is_closed,
    d.is_won,
    case when d.is_closed then cl.closed_at end as closed_at,
    case when d.is_closed then {{ quarter_label('d.close_date') }} end as close_quarter,
    case when d.is_closed then d.close_date - d.created_at::date end as cycle_days,
    ls.lost_at_stage,
    d.lost_reason,
    case when d.is_won then 'Closed won' when d.is_closed then 'Closed lost' else 'Open' end as status,
    coalesce(f.furthest_stage_order, 0) as furthest_stage_order,
    coalesce(p.close_date_pushes, 0) as close_date_pushes,
    coalesce(p.days_pushed, 0) as days_pushed,
    coalesce(c.contacts, 0) as contacts,
    coalesce(c.has_decision_maker, false) as has_decision_maker,
    coalesce(a.activities, 0) as activities,
    coalesce(a.meetings, 0) as meetings,
    coalesce(a.inbound_emails, 0) as inbound_emails,
    a.last_activity_at,
    case when not d.is_closed then x.as_of_date - coalesce(a.last_activity_at, d.created_at)::date end as days_since_last_activity,
    -- CRM hygiene (open deals only)
    (not d.is_closed and d.next_step is null) as flag_missing_next_step,
    (not d.is_closed and d.close_date < x.as_of_date) as flag_close_date_past,
    (not d.is_closed and coalesce(a.last_activity_at, d.created_at)::date < x.as_of_date - {{ var('hygiene_quiet_days') }}) as flag_no_recent_activity,
    d.next_step,
    d.modified_at,
    x.as_of_date
from deals d
cross join as_of x
left join stages s on s.stage_id = d.stage_id
left join closed cl on cl.deal_id = d.deal_id
left join {{ ref('int_deal_company') }} dc on dc.deal_id = d.deal_id
left join {{ ref('dim_companies') }} co on co.company_id = dc.company_id
left join {{ ref('dim_reps') }} r on r.owner_id = d.owner_id
left join lost_stage ls on ls.deal_id = d.deal_id
left join furthest f on f.deal_id = d.deal_id
left join pushes p on p.deal_id = d.deal_id
left join contacts c on c.deal_id = d.deal_id
left join activity a on a.deal_id = d.deal_id
