-- Rep x week: the rep's commit that week, their quota, and (for finished quarters) what they actually won.
select c.owner_id, c.team, c.quarter, c.week_of, c.week_of_quarter, c.commit_amount, c.best_case_amount,
    q.quota_amount, q.is_complete,
    case when q.is_complete then q.won_amount end as final_won
from {{ ref('fct_rep_commits') }} c
left join {{ ref('fct_quota_attainment') }} q on q.owner_id = c.owner_id and q.quarter = c.quarter
