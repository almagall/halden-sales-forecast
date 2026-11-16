-- Deal x week: each open deal as it stood that week, with the score it had then, its change vs the prior week,
-- its top reason and rule-based hygiene flags. Feeds Deal risk and the Deal detail drill-through.
with scores as (
    select distinct on (snapshot_week, deal_id) *
    from {{ source('ml', 'deal_scores') }}
    order by snapshot_week, deal_id, (source = 'production') desc
),
top_factor as (
    select distinct on (snapshot_week, deal_id) snapshot_week, deal_id, factor as top_reason, direction as top_reason_direction
    from {{ source('ml', 'deal_score_factors') }}
    where rank = 1
    order by snapshot_week, deal_id, (source = 'production') desc
),
-- "Stuck in stage": longer than the 75th percentile time in that stage, using only stage exits before that week
weeks_stages as (
    select distinct snapshot_week, stage_id from {{ ref('fct_deal_snapshots') }}
),
dwell as (
    select ws.snapshot_week, ws.stage_id,
        (select percentile_cont(0.75) within group (order by t.days_in_stage)
         from {{ ref('fct_stage_transitions') }} t
         where t.from_stage_id = ws.stage_id and t.exit_date < ws.snapshot_week) as p75_days_in_stage
    from weeks_stages ws
)
select
    s.snapshot_week, s.deal_id, d.deal_name, d.company_name, d.product_line, s.owner_id, s.team, s.segment, s.lead_source,
    s.stage_id, s.amount, s.close_date, s.days_in_stage, s.close_date_pushes, s.days_since_activity,
    s.contacts_engaged, s.decision_maker_engaged, s.has_next_step,
    sc.p_won_this_quarter, sc.p_won_later, sc.p_lost, sc.slip_risk, sc.score_band, sc.model_version, sc.source as score_source,
    sc.p_won_this_quarter - lag(sc.p_won_this_quarter) over (partition by s.deal_id order by s.snapshot_week) as p_change_wow,
    coalesce(s.close_date_this_quarter, false) as closes_this_quarter,
    -- only deals the rep expects to close this quarter can put this quarter at risk
    case when s.close_date_this_quarter then s.amount * (1 - sc.p_won_this_quarter) else 0 end as amount_at_risk,
    tf.top_reason, tf.top_reason_direction,
    (s.days_since_activity >= {{ var('hygiene_quiet_days') }}) as flag_no_recent_activity,
    coalesce(s.close_date_past, false) as flag_close_date_passed,
    (s.close_date_pushes >= 2) as flag_pushed_2plus,
    (s.days_in_stage > dw.p75_days_in_stage) as flag_stuck_in_stage,
    (not coalesce(s.has_next_step, false)) as flag_no_next_step
from {{ ref('fct_deal_snapshots') }} s
join scores sc on sc.snapshot_week = s.snapshot_week and sc.deal_id = s.deal_id
left join {{ ref('fct_deals') }} d on d.deal_id = s.deal_id
left join top_factor tf on tf.snapshot_week = s.snapshot_week and tf.deal_id = s.deal_id
left join dwell dw on dw.snapshot_week = s.snapshot_week and dw.stage_id = s.stage_id
