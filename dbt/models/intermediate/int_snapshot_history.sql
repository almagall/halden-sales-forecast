{{ config(post_hook=["analyze {{ this }}"]) }}
-- Deal properties as they stood at each snapshot, plus how often they had changed by then.
select
    o.snapshot_week,
    o.deal_id,
    max(case when i.property = 'amount' and i.valid_to >= o.snapshot_at then i.value end)::numeric as amount,
    max(case when i.property = 'closedate' and i.valid_to >= o.snapshot_at then i.value end)::date as close_date,
    max(case when i.property = 'hubspot_owner_id' and i.valid_to >= o.snapshot_at then i.value end)::bigint as owner_id,
    coalesce(bool_or(i.property = 'hs_next_step' and i.valid_to >= o.snapshot_at and i.value is not null), false) as has_next_step,
    count(*) filter (where i.property = 'closedate' and i.change_source = 'CRM_UI' and i.previous_value is not null) as close_date_changes,
    count(*) filter (where i.property = 'closedate' and i.change_source = 'CRM_UI'
                     and i.value::date > i.previous_value::date) as close_date_pushes,
    count(*) filter (where i.property = 'amount' and i.previous_value is not null) as amount_changes,
    count(*) filter (where i.property = 'dealstage' and i.previous_value is not null) as stage_changes
from {{ ref('int_snapshot_open_deals') }} o
join {{ ref('int_deal_property_intervals') }} i
  on i.deal_id = o.deal_id
 and i.valid_from < o.snapshot_at
group by 1, 2
