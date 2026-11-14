select
    deal_id,
    property,
    value,
    timestamp   as changed_at,
    source      as change_source
from {{ source('raw_hubspot', 'deal_property_history') }}
