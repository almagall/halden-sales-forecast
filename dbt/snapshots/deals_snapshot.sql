{% snapshot deals_snapshot %}
{{ config(unique_key='hs_object_id', strategy='timestamp', updated_at='modified_at_utc') }}
-- Keeps every version of each deal row as the weekly syncs overwrite raw_hubspot.deals.
select *, hs_lastmodifieddate at time zone 'UTC' as modified_at_utc  -- plain timestamp, matching dbt's snapshot columns
from {{ source('raw_hubspot', 'deals') }}
{% endsnapshot %}
