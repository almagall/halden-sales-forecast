select from_id as deal_id, to_id as contact_id
from {{ source('raw_hubspot', 'deal_contact') }}
