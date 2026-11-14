select from_id as deal_id, to_id as company_id
from {{ source('raw_hubspot', 'deal_company') }}
