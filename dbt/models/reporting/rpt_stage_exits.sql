-- Each time a deal left a stage, and whether it moved forward. Pass rate = advanced / exits.
select deal_id, owner_id, team, segment, lead_source, from_stage_id, from_stage, from_stage_order, advanced,
    entered_at, exited_at, exit_date, exit_quarter, days_in_stage, amount
from {{ ref('fct_stage_transitions') }}
