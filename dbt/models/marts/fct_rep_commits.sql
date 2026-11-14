-- Weekly rep commits with the quarter's eventual result, to measure forecast accuracy by rep.
select
    c.owner_id,
    r.rep_name,
    r.team,
    c.week_of,
    c.quarter,
    (floor((c.week_of - qa.quarter_start) / 7) + 1)::int as week_of_quarter,
    c.commit_amount,
    c.best_case_amount,
    qa.quota_amount,
    case when qa.is_complete then qa.won_amount end as quarter_won_amount,
    case when qa.is_complete then round(qa.won_amount / nullif(c.commit_amount, 0) - 1, 4) end as closed_vs_commit
from {{ ref('stg_sheets__rep_commits') }} c
join {{ ref('dim_reps') }} r using (owner_id)
left join {{ ref('fct_quota_attainment') }} qa on qa.owner_id = c.owner_id and qa.quarter = c.quarter
