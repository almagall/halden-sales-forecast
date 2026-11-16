-- One row per snapshot week x team ('All', 'East', 'West'): every forecast method side by side.
-- Weeks scored in production use production rows; earlier weeks use out-of-sample backtest rows.
with f as (
    select *,
        case when method like 'model%' then 'model' else method end as method_key,
        row_number() over (partition by snapshot_week, coalesce(team, 'All'), case when method like 'model%' then 'model' else method end
                           order by (source = 'production') desc) as pick
    from {{ source('ml', 'forecasts') }}
),
chosen as (select * from f where pick = 1),
wide as (
    select
        snapshot_week, coalesce(team, 'All') as team,
        max(quarter) as quarter, max(week_of_quarter) as week_of_quarter,
        max(quota) as quota, max(won_to_date) as won_to_date, max(actual) as actual,
        max(case when method_key = 'model' then source end) as source,
        max(case when method_key = 'model' then model_version end) as model_version,
        max(case when method_key = 'model' then expected end) as model_expected,
        max(case when method_key = 'model' then p10 end) as model_p10,
        max(case when method_key = 'model' then p50 end) as model_p50,
        max(case when method_key = 'model' then p90 end) as model_p90,
        max(case when method_key = 'model' then p_hit_quota end) as p_hit_quota,
        max(case when method_key = 'model' then expected_open end) as expected_open,
        max(case when method_key = 'model' then expected_new end) as expected_new,
        max(case when method_key = 'crm_stage_probability' then expected end) as crm_expected,
        max(case when method_key = 'historical_stage_rates' then expected end) as historical_expected
    from chosen
    group by 1, 2
),
commits as (
    select quarter, week_of_quarter, team, sum(commit_amount) as rep_commit
    from {{ ref('fct_rep_commits') }} group by 1, 2, 3
    union all
    select quarter, week_of_quarter, 'All', sum(commit_amount)
    from {{ ref('fct_rep_commits') }} group by 1, 2
)
select w.*, c.rep_commit
from wide w
left join commits c on c.quarter = w.quarter and c.week_of_quarter = w.week_of_quarter and c.team = w.team
