"""Read-only Dash view of pipeline outputs. Synthetic and EBA data are never combined."""
import argparse, json
from pathlib import Path
import pandas as pd, plotly.express as px, plotly.graph_objects as go, plotly.io as pio
from dash import Dash, Input, Output, dcc, html, dash_table

ROOT = Path(__file__).resolve().parents[1]
RUN = "PYTHONPATH=src python -m riskdatahub.cli run"
EBA = "PYTHONPATH=src python -m riskdatahub.cli eba --period 202506"
SYN = ["run_summary.json", "reconciliation.json", "source_to_report_certificate.json", "counterparty_exposure.csv",
       "top_counterparties.csv", "country_exposure.csv", "sector_exposure.csv", "collateral_coverage.csv",
       "quality_issues.csv", "remediation_register.csv"]
REAL = ["eba_202506_summary.json", "own_funds_by_nsa_202506.csv", "sovereign_by_nsa_202506.csv", "credit_by_nsa_202506.csv"]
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

GREEN, RED, GREY = "#00695C", "#B71C1C", "#78909C"
pio.templates.default = "plotly_white"
CSS = """body{margin:0;background:#f3f5f8;color:#1f2933;font:14px system-ui,sans-serif}
.side{position:fixed;inset:0 auto 0 0;width:210px;background:#17212f;color:#fff;padding:16px}
.side label{display:block;padding:10px 4px;cursor:pointer}.side label,.side label *{color:#fff!important}.main{margin-left:242px;padding:20px 24px}
.card,.chart{background:#fff;border-radius:12px;box-shadow:0 1px 5px #0002;padding:12px 16px;margin:0 0 14px;min-width:0}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px}.card h3{margin:4px 0}
.pill{display:inline-block;border-radius:20px;padding:4px 12px;color:#fff;font-weight:700}
header{background:linear-gradient(90deg,#17212f,#0072B2);color:#fff;border-radius:12px;padding:14px 20px;margin-bottom:14px}
header h2{margin:0 0 4px}.side input{display:none}.side label{border-radius:8px;margin:2px 0}.side label:hover{background:#ffffff1a}
.side label:has(input:checked){background:#0072B2;font-weight:700}.kpis .card{border-top:4px solid #0072B2}.kpis h3{font-size:19px}
footer{border-top:1px solid #ccd3dc;padding-top:10px;color:#52606d}
@media(max-width:800px){.side{position:static;width:auto}.side label{display:inline-block}.main{margin:0;padding:10px}}"""

def pill(text):
    colour = GREEN if text in ("READY", "PASS", "Proved") else RED if text in ("BLOCKED", "FAIL", "Not proved") else "#8a5300" if text == "Partly proved" else GREY
    return html.Span(text, className="pill", style={"background": colour})

def table(df, id=None, **extra):
    kw = {"id": id} if id else {}
    cols = []
    for c in df.columns:
        col = {"name": c.replace("_", " "), "id": c}
        if pd.api.types.is_float_dtype(df[c]):
            col.update(type="numeric", format={"specifier": ",.2f"})
        cols.append(col)
    rules = [{"if": {"row_index": "odd"}, "backgroundColor": "#f6f8fa"}]
    if "nsa" in df.columns:
        rules.append({"if": {"filter_query": '{nsa} = "OT"'}, "backgroundColor": "#fdf0d5", "fontStyle": "italic"})
    rules += [{"if": {"filter_query": f'{{status}} = "{v}"', "column_id": "status"}, "color": c, "fontWeight": "bold"}
              for v, c in (("PASS", GREEN), ("FAIL", RED)) if "status" in df.columns]
    extra.setdefault("style_data_conditional", rules)
    return html.Div(dash_table.DataTable(data=df.to_dict("records"), columns=cols, sort_action="native", filter_action="native",
        export_format="csv", page_size=10, style_table={"overflowX": "auto"}, style_header={"fontWeight": "bold", "backgroundColor": "#e8eef5"},
        style_cell={"textAlign": "left", "whiteSpace": "normal", "padding": "6px 10px", "fontFamily": "system-ui"}, **kw, **extra), className="card")

def graph(fig, source, id=None):
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=50, b=10), title_font_size=15)
    return html.Div([dcc.Graph(figure=fig, **({"id": id} if id else {})), html.Small(f"Source: {source}")], className="chart")

def bar(df, x, y, title, unit, source, color=None, id=None, flat=False, **kw):
    if df.empty:
        return html.Div("No rows match these filters.", className="card")
    fig = px.bar(df, x=y if flat else x, y=x if flat else y, color=color, title=title, orientation="h" if flat else "v",
                 labels={y: unit}, color_discrete_sequence=[BLUE, ORANGE, GREY], **kw)
    if flat:
        fig.update_yaxes(categoryorder="total ascending", type="category"); fig.update_xaxes(tickformat=",.0f")
        fig.update_traces(hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>")
    else:
        fig.update_yaxes(tickformat=",.2f"); fig.update_traces(hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>")
    return graph(fig, source, id)

def cards(items):
    return html.Div([html.Div([html.Small(k), html.H3(v)], className="card") for k, v in items], className="kpis")

def row(*items):
    return html.Div(list(items), className="row")

def gauge(value, title, source):
    fig = go.Figure(go.Indicator(mode="gauge+number", value=value, number={"suffix": "%"}, title={"text": title},
                                 gauge={"axis": {"range": [0, 100]}, "bar": {"color": BLUE}}))
    return graph(fig, source)

def concentration(d):
    values = d["counterparty_exposure"].exposure_eur.sort_values(ascending=False)
    return {n: values.head(n).sum() / d["run_summary"]["gross_exposure_eur"] for n in (1, 5, 10)}

def donut(df, names, values, title, source):
    df = df.sort_values(values, ascending=False)
    if len(df) > 6:
        df = pd.concat([df.head(5)[[names, values]], pd.DataFrame([{names: "All remaining", values: df[values].iloc[5:].sum()}])])
    fig = px.pie(df, names=names, values=values, hole=.55, title=title, color_discrete_sequence=px.colors.qualitative.Safe)
    fig.update_traces(hovertemplate="%{label}<br>%{value:,.2f} (%{percent})<extra></extra>")
    return graph(fig, source)

def pick(id, values, label):
    return dcc.Dropdown(sorted(values), id=id, multi=True, placeholder=label)

def reset(id):
    return html.Button("Reset filters", id=id, style={"margin": "8px 0"})

def subset(df, column, chosen):
    return df[df[column].isin(chosen)] if chosen else df

def exposure(d, key, col, chosen):
    return bar(subset(d[f"{key}_exposure"], col, chosen), col, "exposure_eur", f"Exposure by {col}", "EUR (synthetic)", f"{key}_exposure.csv", flat=True)

def counterparties(d, size=None, click=None):
    df = d["counterparty_exposure"]
    if size: df = df[df.exposure_eur.between(*size)]
    if click: df = df[df.counterparty_id == click["points"][0]["y"]]
    return df.to_dict("records")

def issues(d, severity, click=None):
    df = subset(d["quality_issues"], "severity", severity)
    if click: df = df[df.rule_id == click["points"][0]["x"]]
    return df.to_dict("records")

def nsa(d, chosen):
    parts = []
    for key, col, title in [("own_funds_by_nsa_202506", "own_funds_eur_million", "Own funds, item 2520101"),
                            ("sovereign_by_nsa_202506", "sovereign_direct_exposure_eur_million", "Sovereign exposure, item 2520810, maturity 8"),
                            ("credit_by_nsa_202506", "risk_exposure_amount_eur_million", "Credit risk exposure amount, item 2520531, STA + IRB")]:
        df = d[key].copy()
        df["share_of_total_pct"] = (100 * df[col] / df[col].sum()).round(2)
        df = subset(df, "nsa", chosen).sort_values(col, ascending=False)
        df["group"] = ["OT aggregate" if n == "OT" else "Country NSA" for n in df.nsa]
        chart = bar(df, "nsa", col, title, "EUR million", key + ".csv", "group", flat=True, pattern_shape="group", hover_data=["share_of_total_pct"])
        if not df.empty:
            chart.children[0].figure.update_layout(height=650)
            chart.children[0].figure.update_traces(hovertemplate="%{y}<br>EUR %{x:,.2f} million<br>%{customdata[0]}% of total<extra></extra>")
        parts += [chart, table(df.drop(columns="group"))]
    return parts

ISO2_NAME = {'AT':'Austria','BE':'Belgium','BG':'Bulgaria','HR':'Croatia','CY':'Cyprus','CZ':'Czechia','DK':'Denmark','EE':'Estonia','FI':'Finland','FR':'France','DE':'Germany','GR':'Greece','HU':'Hungary','IE':'Ireland','IT':'Italy','LV':'Latvia','LT':'Lithuania','LU':'Luxembourg','MT':'Malta','NL':'Netherlands','PL':'Poland','PT':'Portugal','RO':'Romania','SK':'Slovakia','SI':'Slovenia','ES':'Spain','SE':'Sweden','NO':'Norway','IS':'Iceland','LI':'Liechtenstein'}

def credit_kpis(d):
    cre = {c['control_id']: c for c in d['eba_202506_summary']['reconciliation']}['REC-EBA-CRE-001']
    m = cre['measures']
    fmt = lambda k: f"EUR {m[k]['report_total_eur_million']:,.1f} million"
    return cards([('Credit original exposure, 2520501', fmt('original_exposure_eur_million')),
                  ('Credit exposure value, 2520521', fmt('exposure_value_eur_million')),
                  ('Credit risk amount, 2520531', fmt('risk_exposure_amount_eur_million')),
                  *[(f"{n} (share of credit risk amount)", f"EUR {m[k]['report_total_eur_million']:,.1f} million, {100 * m[k]['report_total_eur_million'] / m['risk_exposure_amount_eur_million']['report_total_eur_million']:.1f}%")
                    for n, k in (("STA", "risk_exposure_amount_sta_eur_million"), ("IRB", "risk_exposure_amount_irb_eur_million"))]])

def credit_stacked(d, chosen=None):
    full = d['credit_by_nsa_202506']
    total = full.risk_exposure_amount_eur_million.sum()
    df = subset(full.copy(), 'nsa', chosen)
    if df.empty:
        return html.Div('No rows match these filters.', className='card')
    df = df.sort_values('risk_exposure_amount_eur_million', ascending=True)
    long = df.melt(id_vars='nsa', value_vars=['risk_exposure_amount_sta_eur_million', 'risk_exposure_amount_irb_eur_million'], var_name='approach', value_name='eur_million')
    long['approach'] = long['approach'].map({'risk_exposure_amount_sta_eur_million': 'STA', 'risk_exposure_amount_irb_eur_million': 'IRB'})
    fig = px.bar(long, x='eur_million', y='nsa', color='approach', orientation='h', barmode='stack', title='Credit risk exposure amount by NSA, STA vs IRB (item 2520531)', labels={'eur_million': 'EUR million', 'nsa': 'NSA'}, color_discrete_sequence=[BLUE, ORANGE])
    fig.for_each_trace(lambda t: t.update(customdata=[100 * v / total for v in t.x]))
    fig.update_layout(height=650, legend={'orientation': 'h', 'y': 1.02, 'title': None})
    fig.update_xaxes(tickformat=',.0f')
    fig.update_traces(hovertemplate='%{y}<br>%{fullData.name}: EUR %{x:,.2f} million<br>%{customdata:.2f}% of full total<extra></extra>')
    out = graph(fig, 'credit_by_nsa_202506.csv')
    fig.update_layout(height=650, margin_t=80)
    fig.update_yaxes(dtick=1)
    return out

ISO3 = dict(zip("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE NO IS LI".split(),
    "AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE NOR ISL LIE".split()))

def nsa_map(d, chosen=None):
    df = d['credit_by_nsa_202506'].copy()
    df['share'] = 100 * df.risk_exposure_amount_eur_million / df.risk_exposure_amount_eur_million.sum()
    df = df[df.nsa != 'OT'].copy()
    df['iso3'] = df.nsa.map(ISO3)
    df = df.dropna(subset=['iso3'])
    df['country'] = df.nsa.map(ISO2_NAME)
    fig = px.choropleth(df, locations='iso3', color='risk_exposure_amount_eur_million', scope='europe', hover_name='country', custom_data=['nsa', 'share'],
        title='Credit risk amount, item 2520531, 202506 (OT excluded)', labels={'risk_exposure_amount_eur_million': 'EUR million'}, color_continuous_scale='Blues')
    fig.update_traces(hovertemplate='<b>%{hovertext}</b> (%{customdata[0]})<br>EUR %{z:,.1f} million<br>%{customdata[1]:.2f}% of full total<extra></extra>',
        marker_line_width=[3 if chosen and n in chosen else 0.5 for n in df.nsa], marker_line_color=[ORANGE if chosen and n in chosen else '#666' for n in df.nsa])
    fig.update_layout(height=650, geo=dict(showframe=False, showcoastlines=True))
    out = graph(fig, 'credit_by_nsa_202506.csv; OT aggregate has no country and is not mapped. Orange outline: selected NSA. Map shapes load from cdn.plot.ly (internet needed)')
    fig.update_layout(height=650)
    return out

def ranking(d, chosen=None):
    df = d['credit_by_nsa_202506'][['nsa', 'named_bank_count', 'risk_exposure_amount_eur_million']].copy()
    df['share_of_full_total_pct'] = (100 * df.risk_exposure_amount_eur_million / df.risk_exposure_amount_eur_million.sum()).round(2)
    df = df.sort_values('risk_exposure_amount_eur_million', ascending=False)
    df.insert(0, 'rank', ['aggregate' if n == 'OT' else str(int((df[df.nsa != 'OT'].risk_exposure_amount_eur_million > v).sum()) + 1)
                          for n, v in zip(df.nsa, df.risk_exposure_amount_eur_million)])
    return table(subset(df, 'nsa', chosen))

def credit_view(d, chosen=None):
    return [row(credit_stacked(d, chosen), nsa_map(d, chosen)), html.H3('NSA ranking: credit risk amount, item 2520531, EUR million'), ranking(d, chosen)]

def scope_points(d):
    e = d["eba_202506_summary"]
    checks = {c["control_id"]: c for c in e["reconciliation"]}
    own, sov, cre = checks["REC-EBA-OWN-001"], checks["REC-EBA-SOV-001"], checks["REC-EBA-CRE-001"]
    total = lambda c: f"{c['report_total_eur_million']} {e['amount_unit']}"
    return [f"Reference date {e['period']}. Unit: {e['amount_unit']}, source-backed.",
        f"Population: {own['named_bank_count']} named banks plus {'one' if own['aggregate_row_count'] == 1 else own['aggregate_row_count']} \"{own['aggregate_label']}\" aggregate, "
        f"{own['country_count']} countries plus OT. The aggregate is included in totals and cannot be split into banks.",
        f"Own funds: item {own['item']}, total {total(own)}.",
        f"Sovereign direct exposure: item {sov['item']}, total {total(sov)}. The maturity {sov['maturity_total_code']} filter applies only to sovereign exposure.",
        f"Credit exposure: original exposure item 2520501 total {cre['measures']['original_exposure_eur_million']['report_total_eur_million']} {e['amount_unit']}; "
        f"exposure value item 2520521 total {cre['measures']['exposure_value_eur_million']['report_total_eur_million']} {e['amount_unit']}; "
        f"risk exposure amount item 2520531 total {cre['measures']['risk_exposure_amount_eur_million']['report_total_eur_million']} {e['amount_unit']} "
        f"(STA {cre['measures']['risk_exposure_amount_sta_eur_million']['report_total_eur_million']}, IRB {cre['measures']['risk_exposure_amount_irb_eur_million']['report_total_eur_million']}).",
        f"A passing control shows only that each report total equals the sum of its selected source rows, checked separately for items {own['item']} "
        f"and {sov['item']} (maturity {sov['maturity_total_code']}), and for the credit items (variance {cre['variance_eur_million']}). It does not show that the source data is complete or correctly reported.",
        "Totals are grouped by supervisory authority. They are not national banking-system totals.",
        "Own funds and sovereign direct exposure measure different things, so dividing one by the other would not give a capital, coverage or leverage measure. "
        "No non-performing loan item has been selected or verified, so no figure is shown. Adding one needs a confirmed item code, population and denominator "
        "from the EBA data dictionary."]

def page(name, d):
    s, r = d["run_summary"], d["reconciliation"]
    status, q = d["source_to_report_certificate"]["publication_status"], d["quality_issues"]
    real = name == "EBA real data"
    if name == "Overview":
        flow = go.Figure(go.Sankey(node={"label": [f"Reconciliation {r['status']}", f"Quality {s['quality']['gate']}", f"Publication {status}"],
            "color": [GREEN if r["status"] == "PASS" else RED, GREEN if s["quality"]["gate"] == "PASS" else RED, GREEN if status == "READY" else RED]},
            link={"source": [0, 1], "target": [2, 2], "value": [1, 1]}))
        flow.update_layout(title="Publication gate (widths are not measures)")
        body = [html.H3(["Publication ", pill(status)]), cards([("Gross exposure", f"EUR {s['gross_exposure_eur']:,.2f}"),
            ("Variance", f"EUR {r['variance_eur']:,.2f}"), ("Lineage coverage (as reported)", f"{s['lineage_coverage_pct']}%"),
            ("Exposures", f"{s['exposure_count']:,}")]),
            row(graph(flow, "reconciliation.json, run_summary.json"), gauge(s["quality"]["quality_score_pct"], "Quality score", "run_summary.json")),
            row(donut(d["sector_exposure"], "sector", "exposure_eur", "Exposure by sector (EUR)", "sector_exposure.csv"),
                bar(d["top_counterparties"].nlargest(5, "exposure_eur"), "counterparty_id", "exposure_eur", "Top 5 counterparties", "EUR (synthetic)", "top_counterparties.csv", flat=True))]
    elif name == "Risk exposure":
        col = d["counterparty_exposure"].exposure_eur
        body = [cards([(f"Top {n} share of gross", f"{v:.2%}") for n, v in concentration(d).items()]), reset("risk-reset"),
            row(html.Div([pick("sector", d["sector_exposure"].sector, "Filter sectors"), dcc.Loading(html.Div(exposure(d, "sector", "sector", None), id="sector-view"))]),
                html.Div([pick("country", d["country_exposure"].country, "Filter countries"), dcc.Loading(html.Div(exposure(d, "country", "country", None), id="country-view"))])),
            bar(d["top_counterparties"], "counterparty_id", "exposure_eur", "Top counterparties (click to filter table)", "EUR (synthetic)", "top_counterparties.csv", id="top", flat=True),
            html.P("Exposure size range (EUR). Sector and country filters do not apply to counterparties: the file has neither."),
            dcc.RangeSlider(col.min(), col.max(), value=[col.min(), col.max()], marks=None, tooltip={"placement": "bottom"}, id="size"),
            table(d["counterparty_exposure"], "cp-table")]
    elif name == "Data quality":
        counts = q.groupby(["rule_id", "severity"], as_index=False).size()
        if len(q):
            heat = px.imshow(q.groupby(["severity", "rule_id"]).size().unstack(fill_value=0), text_auto=True, color_continuous_scale="Blues", title="Issues: severity by rule")
            charts = [bar(counts, "rule_id", "size", "Failures by rule (click to filter)", "Issues", "quality_issues.csv", "severity", "rules"),
                row(donut(q.groupby("severity", as_index=False).size(), "severity", "size", "Issues by severity (count)", "quality_issues.csv"), graph(heat, "quality_issues.csv"))]
        else:
            charts = [html.Div("No quality issues in this run.", className="card"), dcc.Graph(id="rules", style={"display": "none"})]
        body = [reset("dq-reset"), pick("severity", q.severity.unique(), "Filter severity"), *charts, table(q, "issues"),
            html.P("Issue ageing is not shown: the issue file has no dates.")]
    elif name == "Reconciliation":
        src = pd.DataFrame(r["source_reconciliations"])
        both = src.melt("source_system", ["control_total_eur", "loaded_total_eur"], "measure", "eur")
        var = px.bar(src, x="source_system", y="amount_variance_eur", title="Variance by source (EUR); dashed lines are tolerance 0.01", color_discrete_sequence=[BLUE])
        for limit in (0.01, -0.01): var.add_hline(y=limit, line_dash="dash")
        cert = d["source_to_report_certificate"]
        body = [html.H3(["REC-EXP-001 ", pill(r["status"]), " Publication ", pill(status)]),
            row(bar(both, "source_system", "eur", "Control versus loaded", "EUR (synthetic)", "reconciliation.json", "measure", barmode="group"), graph(var, "reconciliation.json")),
            table(src), html.Div([html.H4("Source-to-report certificate")] + [html.P([html.B(f"{k}: "), str(v)]) for k, v in cert.items()], className="card")]
    elif name == "Collateral":
        m = dict(zip(d["collateral_coverage"].metric, d["collateral_coverage"].value))
        stale = q[q.rule_id == "DQ-TIM-001"]
        body = [row(gauge(100 * m["collateral_eur"] / m["gross_exposure_eur"], "Collateral / gross exposure", "collateral_coverage.csv"), table(d["collateral_coverage"])),
            html.P("DQ-TIM-001 flags collateral valuations older than 365 days. No segments or valuation dates are in the output files."),
            table(stale, style_data={"backgroundColor": "#fff3e0"}) if len(stale) else html.Div("No stale collateral in this run.", className="card")]
    elif name == "Governance":
        groups = []
        for label, lo, hi in [("Principles 1-2", 1, 2), ("Principles 3-6", 3, 6), ("Principles 7-11", 7, 11), ("Principles 12-14", 12, 14)]:
            items = [x for x in d["principles"].to_dict("records") if lo <= int(x["principle"].split()[0]) <= hi]
            groups += [html.H4(label), html.Div([html.Div([html.P(x["principle"]), pill(x["status"])], className="card") for x in items], className="kpis")]
        body = [html.P("Demonstrates or evidences practices; not a compliance claim."), *groups, html.H4("Control matrix"), table(d["matrix"]),
            html.H4("Remediation register"), table(d["remediation_register"])]
    else:
        e = d["eba_202506_summary"]
        parts = [p.strip() for v in d["sovereign_by_nsa_202506"].country_codes_decoded for p in str(v).split(";") if p.strip()]
        decoded = {p.split("=")[0] for p in parts if "=" in p}
        undecoded = {p for p in parts if "=" not in p}
        checks = e["reconciliation"]
        body = [html.Div(html.B("EBA discontinued the transparency exercise from June 2025; period 202506 is the final reference date, a fixed snapshot."), className="card"),
            html.Div([html.H4("Scope and method"), html.Ul([html.Li(x) for x in scope_points(d)])], className="card"),
            cards([("Country codes", f"{len(decoded)} decoded, {len(undecoded)} undecoded")] +
                  [(c["control_id"], [f"EUR {float(c['report_total_eur_million']):,.4f} million ", pill(c["status"])]) for c in checks]),
            credit_kpis(d),
            reset("eba-reset"), pick("nsa", d["own_funds_by_nsa_202506"].nsa, "Filter NSA: updates charts, map outline and tables"),
            dcc.Loading(html.Div(credit_view(d), id="credit-view")), dcc.Loading(html.Div(nsa(d, None), id="nsa-view")),
            html.H3("Controls"), table(pd.DataFrame([{k: v for k, v in c.items() if not isinstance(v, (dict, list))} for c in checks]).fillna("").astype(str)),
            html.Div([html.H4("Unit evidence (Eurobank)")] + [html.P([html.B(f"{k}: "), str(v)]) for k, v in e["evidence"].items()], className="card"),]
    label = "REAL PUBLIC DATA (EBA 202506, EUR million)" if real else "SYNTHETIC DEMONSTRATION DATA"
    files = "data/derived" if real else "outputs, governance, docs"
    return html.Div([html.Header([html.H2(name), html.B(label)]), *body, html.Footer(f"{label}. Generated from files in {files}. Not a compliance claim.")])

def build(d):
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.index_string = app.index_string.replace("{%css%}", "{%css%}<style>" + CSS + "</style>")
    app.layout = html.Div([html.Nav([html.H2("RiskDataHub"), dcc.RadioItems(id="tab", value=PAGES[0],
        options=[{"label": f" {i}. {p}", "value": p} for i, p in enumerate(PAGES, 1)])], className="side"),
        html.Main(dcc.Loading(html.Div(id="page")), className="main")])
    on = app.callback
    on(Output("page", "children"), Input("tab", "value"))(lambda n: page(n, d))
    on(Output("sector-view", "children"), Input("sector", "value"))(lambda v: exposure(d, "sector", "sector", v))
    on(Output("country-view", "children"), Input("country", "value"))(lambda v: exposure(d, "country", "country", v))
    on(Output("cp-table", "data"), Input("size", "value"), Input("top", "clickData"))(lambda v, c: counterparties(d, v, c))
    col = d["counterparty_exposure"].exposure_eur
    on(Output("sector", "value"), Output("country", "value"), Output("size", "value"), Output("top", "clickData"),
       Input("risk-reset", "n_clicks"), prevent_initial_call=True)(lambda n: (None, None, [col.min(), col.max()], None))
    on(Output("issues", "data"), Input("severity", "value"), Input("rules", "clickData"))(lambda v, c: issues(d, v, c))
    on(Output("severity", "value"), Output("rules", "clickData"), Input("dq-reset", "n_clicks"), prevent_initial_call=True)(lambda n: (None, None))
    on(Output("nsa-view", "children"), Input("nsa", "value"))(lambda v: nsa(d, v))
    on(Output("credit-view", "children"), Input("nsa", "value"))(lambda v: credit_view(d, v))
    on(Output("nsa", "value"), Input("eba-reset", "n_clicks"), prevent_initial_call=True)(lambda n: None)
    return app

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--port", type=int, default=8050)
    build(load()).run(debug=False, port=a.parse_args().port)
