-- Every exit from an open stage, with the deal's attributes, for conversion and velocity analysis.
select
    e.deal_id,
    e.from_stage_id,
    e.from_stage,
    e.from_stage_order,
    e.to_stage_id,
    e.advanced,
    e.entered_at,
    e.exited_at,
    e.exited_at::date as exit_date,
    {{ quarter_label('e.exited_at') }} as exit_quarter,
    e.days_in_stage,
    d.owner_id,
    d.rep_name,
    d.team,
    d.segment,
    d.lead_source,
    d.product_line,
    d.amount
from {{ ref('int_deal_stage_exits') }} e
join {{ ref('fct_deals') }} d using (deal_id)
