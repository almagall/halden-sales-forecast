select
    d::date                                         as date,
    extract(year from d)::int                       as year,
    extract(quarter from d)::int                    as quarter_number,
    {{ quarter_label('d') }}                        as quarter,
    date_trunc('quarter', d)::date                  as quarter_start,
    (date_trunc('quarter', d) + interval '3 month - 1 day')::date as quarter_end,
    date_trunc('month', d)::date                    as month_start,
    to_char(d, 'Mon YYYY')                          as month_name,
    date_trunc('week', d)::date                     as week_start,
    (floor((d::date - date_trunc('quarter', d)::date) / 7) + 1)::int as week_of_quarter,
    extract(isodow from d) < 6                      as is_weekday
from generate_series('2024-07-01'::date, '2027-12-31'::date, interval '1 day') as d
