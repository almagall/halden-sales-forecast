{{ config(post_hook=["analyze {{ this }}"]) }}
-- Engagement on each deal as the CRM showed it at each snapshot (activities count once logged).
with activities as (
    select a.*, coalesce(c.is_decision_maker, false) as with_decision_maker
    from {{ ref('stg_hubspot__activities') }} a
    left join {{ ref('stg_hubspot__contacts') }} c using (contact_id)
)
select
    o.snapshot_week,
    o.deal_id,
    count(a.activity_id) as activities_total,
    count(a.activity_id) filter (where a.occurred_at >= o.snapshot_at - interval '14 day') as activities_14d,
    count(a.activity_id) filter (where a.occurred_at >= o.snapshot_at - interval '30 day') as activities_30d,
    count(a.activity_id) filter (where a.activity_type = 'Meeting' and a.occurred_at >= o.snapshot_at - interval '30 day') as meetings_30d,
    count(a.activity_id) filter (where a.activity_type = 'Email' and a.direction = 'Inbound'
                                 and a.occurred_at >= o.snapshot_at - interval '30 day') as inbound_emails_30d,
    count(a.activity_id) filter (where a.activity_type = 'Email' and a.direction = 'Outbound'
                                 and a.occurred_at >= o.snapshot_at - interval '30 day') as outbound_emails_30d,
    count(distinct a.contact_id) as contacts_engaged,
    coalesce(bool_or(a.with_decision_maker), false) as decision_maker_engaged,
    max(a.occurred_at) as last_activity_at
from {{ ref('int_snapshot_open_deals') }} o
left join activities a
  on a.deal_id = o.deal_id
 and a.logged_at < o.snapshot_at
group by 1, 2
