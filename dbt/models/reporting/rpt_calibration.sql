-- Out-of-sample (backtest) scores of deals whose outcome is known, bucketed by predicted chance of winning this quarter.
with s as (
    select sc.snapshot_week, sn.snapshot_quarter as quarter, sn.quarter_end, sc.p_won_this_quarter,
        (sn.outcome = 'won_this_quarter')::int as won_this_quarter
    from {{ source('ml', 'deal_scores') }} sc
    join {{ ref('fct_deal_snapshots') }} sn on sn.snapshot_week = sc.snapshot_week and sn.deal_id = sc.deal_id
    where sc.source = 'backtest' and sn.outcome is not null
)
select quarter, quarter_end, least(floor(p_won_this_quarter * 10), 9)::int as bucket,
    count(*) as deals, avg(p_won_this_quarter) as avg_predicted, avg(won_this_quarter::numeric) as actual_rate
from s
group by 1, 2, 3
