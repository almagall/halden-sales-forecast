select
    pipeline_id,
    pipeline_label,
    stage_id,
    label                   as stage_name,
    display_order           as stage_order,
    probability::numeric    as crm_probability,
    is_closed
from {{ source('raw_hubspot', 'pipeline_stages') }}
