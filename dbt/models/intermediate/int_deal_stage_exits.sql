-- One row per time a deal left an open stage: advanced to the next stage, or was lost there.
with stages as (
    select * from {{ ref('stg_hubspot__pipeline_stages') }}
),
visits as (
    select
        deal_id,
        value as stage_id,
        valid_from as entered_at,
        valid_to as exited_at,
        lead(value) over (partition by deal_id order by valid_from) as next_stage_id
    from {{ ref('int_deal_property_intervals') }}
    where property = 'dealstage'
)
select
    v.deal_id,
    v.stage_id as from_stage_id,
    s.stage_name as from_stage,
    s.stage_order as from_stage_order,
    v.next_stage_id as to_stage_id,
    v.entered_at,
    v.exited_at,
    round(extract(epoch from v.exited_at - v.entered_at) / 86400.0, 1) as days_in_stage,
    n.stage_order = s.stage_order + 1 as advanced
from visits v
join stages s on s.stage_id = v.stage_id
join stages n on n.stage_id = v.next_stage_id
where not s.is_closed
  and (n.stage_order = s.stage_order + 1 or v.next_stage_id = 'closedlost')
