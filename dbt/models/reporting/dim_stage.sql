select stage_id, stage_name as stage, stage_order, crm_probability, is_closed
from {{ ref('stg_hubspot__pipeline_stages') }}
