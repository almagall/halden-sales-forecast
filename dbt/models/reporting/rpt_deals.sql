-- Every deal (open and closed) for conversion, cycle, lead source and lost-reason analysis.
-- Visuals filter on created_at / closed_at against the as-of week, so nothing after that week is shown.
select deal_id, deal_name, company_name, owner_id, team, segment, lead_source, product_line, is_existing_customer,
    amount, created_at, created_date, created_quarter, close_date, closed_at, closed_at::date as closed_date, close_quarter,
    is_closed, is_won, cycle_days, lost_at_stage, lost_reason, stage_id
from {{ ref('fct_deals') }}
