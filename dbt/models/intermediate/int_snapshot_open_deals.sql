{{ config(post_hook=["create index if not exists ix_snap_open on {{ this }} (deal_id, snapshot_week)", "analyze {{ this }}"]) }}
-- Every (Monday, deal) pair where the deal was in an open stage at the start of that Monday.
with weeks as (
    select w::date as snapshot_week, (w::date)::timestamp at time zone 'UTC' as snapshot_at
    from generate_series(
        '{{ var("first_snapshot_week") }}'::date,
        (select as_of_date + 1 from {{ ref('int_data_as_of') }}),
        interval '7 day'
    ) as w
)
select w.snapshot_week, w.snapshot_at, i.deal_id, i.value as stage_id, i.valid_from as stage_entered_at
from weeks w
join {{ ref('int_deal_property_intervals') }} i
  on i.property = 'dealstage'
 and i.valid_from < w.snapshot_at
 and i.valid_to >= w.snapshot_at
where i.value in ('qualified', 'discovery', 'proposal', 'negotiation')
