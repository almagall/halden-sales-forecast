{# '2026Q4' style label for a date or timestamp expression #}
{% macro quarter_label(expr) -%}
    to_char(({{ expr }})::date, 'YYYY"Q"Q')
{%- endmacro %}
