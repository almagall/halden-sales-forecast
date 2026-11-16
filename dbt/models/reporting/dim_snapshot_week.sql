-- The "as of week" slicer: one row per weekly snapshot that has deal scores (out-of-sample backtest or
-- production). Every page filters to what was known that week.
with scored as (select distinct snapshot_week from {{ source('ml', 'deal_scores') }})
select distinct
    s.snapshot_week,
    s.snapshot_quarter as quarter,
    s.quarter_start,
    s.quarter_end,
    (s.snapshot_week - s.quarter_start) / 7 + 1 as week_of_quarter,
    to_char(s.snapshot_week, 'Mon DD, YYYY') as week_label,
    s.snapshot_week = (select max(snapshot_week) from scored) as is_latest
from {{ ref('fct_deal_snapshots') }} s
join scored using (snapshot_week)
