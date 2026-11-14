{{ config(post_hook=[
    "create index if not exists ix_deal_prop_intervals on {{ this }} (deal_id, property, valid_from)",
    "analyze {{ this }}"
]) }}
-- Each tracked deal property as validity intervals: value held from valid_from until valid_to.
select
    deal_id,
    property,
    value,
    lag(value) over (partition by deal_id, property order by changed_at) as previous_value,
    change_source,
    changed_at as valid_from,
    coalesce(
        lead(changed_at) over (partition by deal_id, property order by changed_at),
        'infinity'::timestamptz
    ) as valid_to
from {{ ref('stg_hubspot__deal_property_history') }}
