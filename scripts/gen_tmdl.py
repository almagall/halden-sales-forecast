"""Generate the Power BI semantic model's table definitions (TMDL) from the reporting views.

    uv run python scripts/gen_tmdl.py            # rewrites powerbi/<project>.SemanticModel/definition/tables/*.tmdl

Each table loads one reporting view through a shared Neon connection ('Halden DB'), with column types
taken from Postgres. Measures live in their own table ('_Measures') and are not touched by this script.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml.data import read  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MODEL = next((ROOT / "powerbi").glob("*.SemanticModel")) / "definition"

# view -> friendly table name in the report
TABLES = {
    "dim_snapshot_week": "Dimension - Snapshot Week",
    "dim_team": "Dimension - Team",
    "dim_rep": "Dimension - Rep",
    "dim_stage": "Dimension - Stage",
    "rpt_forecast_weekly": "Fact - Forecast",
    "rpt_forecast_accuracy": "Fact - Forecast Accuracy",
    "rpt_deal_weekly": "Fact - Deal Week",
    "rpt_deal_factors": "Fact - Deal Factors",
    "rpt_deals": "Dimension - Deal",
    "rpt_stage_exits": "Fact - Stage Exits",
    "rpt_rep_commits": "Fact - Rep Commits",
    "rpt_rep_quarter": "Fact - Rep Quarter",
    "rpt_activities": "Fact - Activities",
    "rpt_calibration": "Fact - Calibration",
    "rpt_model_health": "Fact - Model Health",
    "rpt_feature_drift": "Fact - Feature Drift",
    "rpt_model_versions": "Fact - Model Versions",
}

TYPES = {
    "text": ("string", None),
    "character varying": ("string", None),
    "integer": ("int64", "0"),
    "bigint": ("int64", "0"),
    "smallint": ("int64", "0"),
    "numeric": ("double", None),
    "double precision": ("double", None),
    "real": ("double", None),
    "boolean": ("boolean", None),
    "date": ("dateTime", "Short Date"),
    "timestamp with time zone": ("dateTime", "General Date"),
    "timestamp without time zone": ("dateTime", "General Date"),
}

# text labels sorted by another column (e.g. "Nov 16, 2026" in date order)
SORT_BY = {("dim_snapshot_week", "week_label"): "snapshot_week", ("dim_stage", "stage"): "stage_order",
           ("rpt_calibration", "band"): "bucket"}

# column display formats (e.g. week numbers shown as W1, W2 on chart axes)
FORMATS = {("rpt_forecast_weekly", "week_of_quarter"): '"W"0', ("rpt_forecast_accuracy", "week_of_quarter"): '"W"0',
           ("rpt_activities", "activity_date"): "mmm d"}

# calculated columns added after the view's columns (DAX; computed in the model, nothing changes in the database)
CALC_COLUMNS = {
    # 10-point band label for the calibration chart and table ("20–30%"); sorts by bucket
    "rpt_calibration": [(
        "band",
        ["FORMAT ( 'Fact - Calibration'[bucket] * 10, \"0\" ) & \"–\" & FORMAT ( 'Fact - Calibration'[bucket] * 10 + 10, \"0\" ) & \"%\""],
    )],
    "rpt_deals": [(
        "deal_label",
        # unique row label for tables: deal names can repeat (same company, same product), so a repeated
        # name gets its HubSpot record ID; FILTER (not CALCULATE) avoids a circular dependency in a calc column
        [
            "VAR _n = 'Dimension - Deal'[deal_name]",
            "VAR _dups = COUNTROWS ( FILTER ( 'Dimension - Deal', 'Dimension - Deal'[deal_name] = _n ) )",
            "RETURN IF ( _dups > 1, _n & \"  ·  ID \" & 'Dimension - Deal'[deal_id], _n )",
        ],
    )],
}

# keys and ids: never summed
NO_SUM = ("_id", "id", "rank", "bucket", "version", "week_of_quarter", "stage_order", "first_week_within_10")


def q(name: str) -> str:
    return f"'{name}'" if any(c in name for c in " -.'") else name


def tag(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"halden/{name}"))


def table_tmdl(view: str, name: str, cols) -> str:
    lines = [f"table {q(name)}", f"\tlineageTag: {tag(name)}", ""]
    for col, pgtype in cols:
        dtype, fmt = TYPES.get(pgtype, ("string", None))
        summ = "none" if dtype in ("string", "boolean", "dateTime") or col.endswith(NO_SUM) else "sum"
        lines += [f"\tcolumn {q(col)}", f"\t\tdataType: {dtype}"]
        if (view, col) in SORT_BY:
            lines.append(f"\t\tsortByColumn: {SORT_BY[(view, col)]}")
        fmt = FORMATS.get((view, col), fmt)
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tlineageTag: {tag(name + '/' + col)}", f"\t\tsummarizeBy: {summ}", f"\t\tsourceColumn: {col}", ""]
        if pgtype == "date":
            lines += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
    for cname, dax in CALC_COLUMNS.get(view, []):
        lines += [f"\tcolumn {q(cname)} =", *[f"\t\t\t{d}" for d in dax], "\t\tdataType: string"]
        if (view, cname) in SORT_BY:
            lines.append(f"\t\tsortByColumn: {SORT_BY[(view, cname)]}")
        lines += [f"\t\tlineageTag: {tag(name + '/' + cname)}", "\t\tsummarizeBy: none", ""]
    lines += [
        f"\tpartition {q(name)} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = #\"Halden DB\",",
        f"\t\t\t\t    Data = Source{{[Schema = \"reporting\", Item = \"{view}\"]}}[Data]",
        "\t\t\t\tin",
        "\t\t\t\t    Data",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(lines)


EXPRESSIONS = '''expression Server = "ep-morning-snow-ar8hyiwt-pooler.c-4.us-west-2.aws.neon.tech" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
\tlineageTag: {t1}

\tannotation PBI_ResultType = Text

expression Database = "halden" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
\tlineageTag: {t2}

\tannotation PBI_ResultType = Text

expression 'Halden DB' =
\t\tlet
\t\t    Source = PostgreSQL.Database(Server, Database, [CreateNavigationProperties = false])
\t\tin
\t\t    Source
\tlineageTag: {t3}

\tannotation PBI_NavigationStepName = Navigation

\tannotation PBI_ResultType = Table

'''


def main():
    cols = read(
        "select table_name, column_name, data_type from information_schema.columns "
        "where table_schema = 'reporting' order by table_name, ordinal_position"
    )
    tables = MODEL / "tables"
    tables.mkdir(exist_ok=True)
    for view, name in TABLES.items():
        c = cols[cols.table_name == view]
        if c.empty:
            raise SystemExit(f"View reporting.{view} not found. Run: uv run python -m flows.run_dbt build")
        (tables / f"{name}.tmdl").write_text(table_tmdl(view, name, list(zip(c.column_name, c.data_type))))
    (MODEL / "expressions.tmdl").write_text(
        EXPRESSIONS.format(t1=tag("expr/Server"), t2=tag("expr/Database"), t3=tag("expr/HaldenDB"))
    )
    print(f"Wrote {len(TABLES)} tables and expressions.tmdl to {MODEL.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
