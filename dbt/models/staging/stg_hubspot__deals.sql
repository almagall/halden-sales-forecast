select
    hs_object_id                            as deal_id,
    dealname                                as deal_name,
    pipeline                                as pipeline_id,
    dealstage                               as stage_id,
    amount::numeric(14, 2)                  as amount,
    createdate                              as created_at,
    (closedate at time zone 'UTC')::date    as close_date,
    hubspot_owner_id                        as owner_id,
    dealtype = 'existingbusiness'           as is_existing_customer,
    nullif(trim(hs_next_step), '')          as next_step,
    hs_analytics_source                     as lead_source_detail,
    case hs_analytics_source
        when 'REFERRALS' then 'Referral'
        when 'ORGANIC_SEARCH' then 'Inbound web'
        when 'DIRECT_TRAFFIC' then 'Inbound web'
        when 'OFFLINE' then 'Outbound'
        when 'PAID_SOCIAL' then 'Paid social'
        else 'Other'
    end                                     as lead_source,
    case product_line
        when 'equipment_purchase' then 'Equipment purchase'
        when 'equipment_lease' then 'Equipment lease'
        when 'service_contract' then 'Service contract'
        when 'retrofit_upgrade' then 'Retrofit / upgrade'
        else product_line
    end                                     as product_line,
    closed_lost_reason                      as lost_reason,
    dealstage in ('closedwon', 'closedlost') as is_closed,
    dealstage = 'closedwon'                 as is_won,
    hs_lastmodifieddate                     as modified_at
from {{ source('raw_hubspot', 'deals') }}
