-- Rep x quarter: quota, closed-won bookings and attainment.
with won as (
    select owner_id, close_quarter as quarter, sum(amount) as won_amount, count(*) as won_deals
    from {{ ref('fct_deals') }}
    where is_won
    group by 1, 2
)
select
    q.owner_id,
    r.rep_name,
    r.team,
    q.quarter,
    q.quarter_start,
    (q.quarter_start + interval '3 month - 1 day')::date as quarter_end,
    q.quota_amount,
    coalesce(w.won_amount, 0) as won_amount,
    coalesce(w.won_deals, 0) as won_deals,
    round(coalesce(w.won_amount, 0) / nullif(q.quota_amount, 0), 4) as attainment,
    (q.quarter_start + interval '3 month - 1 day')::date <= x.as_of_date as is_complete
from {{ ref('stg_sheets__quotas') }} q
join {{ ref('dim_reps') }} r using (owner_id)
left join won w on w.owner_id = q.owner_id and w.quarter = q.quarter
cross join {{ ref('int_data_as_of') }} x
