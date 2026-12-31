"""Read-only Dash view of pipeline outputs. Synthetic and EBA data are never combined."""
import argparse, json
from pathlib import Path
import pandas as pd, plotly.express as px
from dash import Dash, Input, Output, dcc, html, dash_table

ROOT = Path(__file__).resolve().parents[1]
RUN = "PYTHONPATH=src python -m riskdatahub.cli run"
EBA = "PYTHONPATH=src python -m riskdatahub.cli eba --period 202506"
SYN = ["run_summary.json", "reconciliation.json", "source_to_report_certificate.json", "counterparty_exposure.csv",
       "top_counterparties.csv", "country_exposure.csv", "sector_exposure.csv", "collateral_coverage.csv",
       "quality_issues.csv", "remediation_register.csv"]
REAL = ["eba_202506_summary.json", "own_funds_by_nsa_202506.csv", "sovereign_by_nsa_202506.csv"]
PAGES = ["Overview", "Risk exposure", "Data quality", "Reconciliation", "Collateral", "Governance", "EBA real data"]
BLUE, ORANGE = "#0072B2", "#E69F00"

def read(path, command):
    if not path.exists():
        raise FileNotFoundError(f"Missing {path.name}. Generate it with: {command}")
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    return pd.read_csv(path, keep_default_na=False)

def load(root=ROOT, outputs=None):
    out = Path(outputs or root / "outputs")
    d = {n.split(".")[0]: read(out / n, RUN) for n in SYN}
    d.update({n.split(".")[0]: read(root / "data/derived" / n, EBA) for n in REAL})
    d["matrix"] = read(root / "governance/bcbs239_control_matrix.csv", "git checkout governance")
    mapping = root / "docs/bcbs239_mapping.md"
    if not mapping.exists():
        raise FileNotFoundError("Missing bcbs239_mapping.md. Restore with: git checkout docs")
    cells = [[c.strip() for c in l.split("|")[1:-1]] for l in mapping.read_text(encoding="utf-8").splitlines() if l.startswith("|")]
    d["principles"] = pd.DataFrame([{"principle": c[0], "status": c[3]} for c in cells if c[0][:1].isdigit()])
    return d

def table(df, id=None):
    kw = {"id": id} if id else {}
    return dash_table.DataTable(data=df.to_dict("records"), columns=[{"name": c, "id": c} for c in df.columns],
        sort_action="native", filter_action="native", export_format="csv", page_size=12,
        style_table={"overflowX": "auto"}, style_cell={"textAlign": "left", "whiteSpace": "normal"}, **kw)

def bar(df, x, y, title, unit, source, color=None, id=None):
    fig = px.bar(df, x=x, y=y, color=color, title=title, labels={y: unit}, color_discrete_sequence=[BLUE, ORANGE])
    fig.update_yaxes(tickformat=",.0f"); fig.update_traces(hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>")
    return html.Div([dcc.Graph(figure=fig, **({"id": id} if id else {})), html.Small(f"Source: {source}")])

def cards(items):
    return html.Div([html.Div([html.Small(k), html.H3(v)], style={"border": "1px solid #999", "padding": "0 16px"}) for k, v in items],
                    style={"display": "flex", "flexWrap": "wrap", "gap": "12px"})

def pick(id, values, label):
    return dcc.Dropdown(sorted(values), id=id, multi=True, placeholder=label)

def subset(df, column, chosen):
    return df[df[column].isin(chosen)] if chosen else df

def exposure(d, key, col, chosen):
    return bar(subset(d[f"{key}_exposure"], col, chosen), col, "exposure_eur", f"Exposure by {col}", "EUR (synthetic)", f"{key}_exposure.csv")

def issues(d, severity, click=None):
    df = subset(d["quality_issues"], "severity", severity)
    if click: df = df[df.rule_id == click["points"][0]["x"]]
    return df.to_dict("records")

def nsa(d, chosen):
    parts = []
    for key, col, title in [("own_funds_by_nsa_202506", "own_funds_eur_million", "Own funds, item 2520101"),
                            ("sovereign_by_nsa_202506", "sovereign_direct_exposure_eur_million", "Sovereign exposure, item 2520810, maturity 8")]:
        df = subset(d[key], "nsa", chosen).copy()
        df["group"] = ["OT aggregate" if n == "OT" else "Country NSA" for n in df.nsa]
        parts += [bar(df, "nsa", col, title, "EUR million", key + ".csv", "group"), table(df)]
    return parts

def page(name, d):
    s, r = d["run_summary"], d["reconciliation"]
    status = d["source_to_report_certificate"]["publication_status"]
    synthetic = html.P("SYNTHETIC DEMONSTRATION DATA", style={"fontWeight": "bold"})
    if name == "Overview":
        body = [html.H2(f"Publication: {status}"), cards([("Gross exposure", f"EUR {s['gross_exposure_eur']:,.2f}"),
            ("Variance", f"EUR {r['variance_eur']:,.2f}"), ("Lineage coverage (as reported)", f"{s['lineage_coverage_pct']}%"),
            ("Quality score", f"{s['quality']['quality_score_pct']}%")])]
    elif name == "Risk exposure":
        body = [bar(d["top_counterparties"], "counterparty_id", "exposure_eur", "Top counterparties", "EUR (synthetic)", "top_counterparties.csv"),
            pick("sector", d["sector_exposure"].sector, "Filter sectors"), dcc.Loading(html.Div(exposure(d, "sector", "sector", None), id="sector-view")),
            pick("country", d["country_exposure"].country, "Filter countries"), dcc.Loading(html.Div(exposure(d, "country", "country", None), id="country-view")),
            html.P("Counterparty files carry no sector or country, so these filters do not apply to them."), table(d["counterparty_exposure"])]
    elif name == "Data quality":
        q = d["quality_issues"]; counts = q.groupby(["rule_id", "severity"], as_index=False).size()
        chart = bar(counts, "rule_id", "size", "Failures by rule", "Issues", "quality_issues.csv", "severity", "rules") if len(q) else html.P("No quality issues in this run.")
        body = [chart if len(q) else html.Div([chart, dcc.Graph(id="rules", style={"display": "none"})]),
            pick("severity", q.severity.unique(), "Filter severity; click a bar to filter by rule"), table(q, "issues"),
            html.P("Issue ageing is not shown: the issue file has no dates.")]
    elif name == "Reconciliation":
        src = pd.DataFrame(r["source_reconciliations"])
        body = [html.H3(f"REC-EXP-001: {r['status']}. Publication: {status}"), html.P("Tolerance EUR 0.01. Publication needs reconciliation and quality controls to pass."),
            bar(src, "source_system", "loaded_total_eur", "Loaded total by source", "EUR (synthetic)", "reconciliation.json"), table(src),
            html.H4("Certificate"), table(pd.DataFrame(d["source_to_report_certificate"].items(), columns=["field", "value"]))]
    elif name == "Collateral":
        q = d["quality_issues"]
        body = [table(d["collateral_coverage"]), html.Small("Source: collateral_coverage.csv (portfolio level only; no segments or valuation dates)"),
            html.H4("STALE collateral, rule DQ-TIM-001 (365 days)"), table(q[q.rule_id == "DQ-TIM-001"])]
    elif name == "Governance":
        body = [html.P("Demonstrates or evidences practices; not a compliance claim."), table(d["principles"]), table(d["matrix"]),
            html.H4("Remediation register"), table(d["remediation_register"]), html.P(f"Lineage coverage as reported: {s['lineage_coverage_pct']}%")]
    else:
        e = d["eba_202506_summary"]
        synthetic = html.P("REAL PUBLIC DATA: EBA Transparency Exercise, period 202506, EUR million. Kept separate from synthetic data.", style={"fontWeight": "bold"})
        codes = {p.split("=")[0].strip(): p for v in d["sovereign_by_nsa_202506"].country_codes_decoded for p in str(v).split(";") if p.strip()}
        body = [html.P("EBA discontinued the transparency exercise from June 2025; period 202506 is the final reference date, a fixed snapshot."),
            html.P(f"Country codes listed as decoded: {len(codes)}"), table(pd.DataFrame(e["reconciliation"]).astype(str)),
            html.H4("Unit evidence (Eurobank)"), table(pd.DataFrame(e["evidence"].items(), columns=["field", "value"])),
            pick("nsa", d["own_funds_by_nsa_202506"].nsa, "Filter NSA"), dcc.Loading(html.Div(nsa(d, None), id="nsa-view"))]
    return html.Div([synthetic, *body])

def build(d):
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.layout = html.Div([html.H1("RiskDataHub dashboard"), dcc.Tabs(id="tab", value=PAGES[0], children=[dcc.Tab(label=p, value=p) for p in PAGES]),
        html.Div(id="page")], style={"fontFamily": "sans-serif", "maxWidth": "1200px", "margin": "auto", "padding": "8px"})
    app.callback(Output("page", "children"), Input("tab", "value"))(lambda n: page(n, d))
    app.callback(Output("sector-view", "children"), Input("sector", "value"))(lambda v: exposure(d, "sector", "sector", v))
    app.callback(Output("country-view", "children"), Input("country", "value"))(lambda v: exposure(d, "country", "country", v))
    app.callback(Output("issues", "data"), Input("severity", "value"), Input("rules", "clickData"))(lambda v, c: issues(d, v, c))
    app.callback(Output("nsa-view", "children"), Input("nsa", "value"))(lambda v: nsa(d, v))
    return app

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--port", type=int, default=8050)
    build(load()).run(debug=False, port=a.parse_args().port)
