-- Finished quarters only: each method's absolute % error by week, and the first week from which it stayed within 10%.
with f as (
    select quarter, week_of_quarter, team, actual, quota,
        unnest(array['Model', 'Historical rates', 'CRM stage %', 'Rep commit']) as method,
        unnest(array[model_expected, historical_expected, crm_expected, rep_commit]) as forecast
    from {{ ref('rpt_forecast_weekly') }}
    where actual is not null and actual > 0
),
e as (
    select *, abs(forecast - actual) / actual as abs_pct_error from f where forecast is not null
)
select e.*,
    abs_pct_error <= 0.10 as within_10,
    -- first week from which the forecast stayed within 10% for the rest of the quarter
    nullif(least(coalesce(max(case when abs_pct_error > 0.10 then week_of_quarter end)
                                  over (partition by quarter, team, method) + 1, 1),
                 max(week_of_quarter) over (partition by quarter, team, method) + 1),
           max(week_of_quarter) over (partition by quarter, team, method) + 1) as first_week_within_10  -- null = never
from e
