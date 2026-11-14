-- Close date moved later by a rep (automation updates at close don't count).
with changes as (
    select
        deal_id,
        valid_from as changed_at,
        change_source,
        value::date as close_date,
        lag(value::date) over (partition by deal_id order by valid_from) as previous_close_date
    from {{ ref('int_deal_property_intervals') }}
    where property = 'closedate'
)
select deal_id, changed_at as pushed_at, previous_close_date, close_date, close_date - previous_close_date as days_pushed
from changes
where change_source = 'CRM_UI'
  and previous_close_date is not null
  and close_date > previous_close_date
