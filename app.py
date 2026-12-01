import streamlit as st
import sqlite3
import json
from datetime import datetime
from io import BytesIO

import numpy as np
import numpy_financial as npf
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# ------------------------------------------------------------
# VENTURA | Know Before You Invest
# Educational investment decision-support prototype
# ------------------------------------------------------------

st.set_page_config(
    page_title="VENTURA | Know Before You Invest",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = "ventura.db"

# Palette: parchment, emerald, antique gold, muted rosewood
PAPER = "#F5F0E6"
PAPER_DARK = "#EAE0CF"
INK = "#24352D"
EMERALD = "#315C49"
EMERALD_DARK = "#234637"
GOLD = "#B18A50"
BURGUNDY = "#7A3E45"
MUTED = "#77756C"
WHITE = "#FFFCF5"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@500;600;700&display=swap');
:root { --paper:#F5F0E6; --ink:#24352D; --green:#315C49; --gold:#B18A50; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; color:var(--ink); }
.stApp { background:
  radial-gradient(ellipse at 10% 0%, rgba(177,138,80,.09), transparent 36%),
  linear-gradient(135deg,#F7F2E9 0%,#F1EADB 100%); }
.block-container { padding-top:1.7rem; padding-bottom:3rem; max-width:1450px; }
h1,h2,h3,.serif { font-family:'Playfair Display',serif !important; color:#24352D; }
h1 { letter-spacing:.02em; }
[data-testid="stSidebar"] { background:#EAE0CF; border-right:1px solid #D6C5A8; }
[data-testid="stSidebar"] * { color:#24352D; }
[data-testid="stMetric"] { background:#FFFCF5; border:1px solid #D9C9AC; padding:16px 18px; border-radius:13px; box-shadow:0 4px 16px rgba(61,48,29,.04); }
[data-testid="stMetricLabel"] { color:#77756C; }
[data-testid="stMetricValue"] { color:#315C49; font-family:'Playfair Display',serif; }
.stButton > button, .stDownloadButton > button { background:#315C49; color:#FFF9ED; border:1px solid #315C49; border-radius:8px; padding:.55rem 1rem; font-weight:600; }
.stButton > button:hover, .stDownloadButton > button:hover { background:#234637; color:white; border-color:#B18A50; }
.stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"], .stTextArea textarea { background:#FFFCF5; border-color:#D9C9AC; border-radius:8px; }
hr { border-color:#D9C9AC; }
.eyebrow { text-transform:uppercase; letter-spacing:.22em; font-size:.68rem; color:#9A7948; font-weight:700; }
.hero { background:linear-gradient(115deg,#254636,#315C49 62%,#456A54); color:#FFF9ED; border:1px solid #B18A50; border-radius:18px; padding:34px 38px; position:relative; overflow:hidden; }
.hero h1 { color:#FFF9ED !important; font-size:3rem; margin:0; }
.hero p { color:#F1E7D4; max-width:720px; font-size:1rem; }
.hero .ornament { color:#D9B77D; letter-spacing:.4em; font-size:.8rem; }
.panel { background:#FFFCF5; border:1px solid #D9C9AC; border-radius:14px; padding:20px 22px; }
.section-kicker { color:#9A7948; font-size:.68rem; text-transform:uppercase; letter-spacing:.18em; font-weight:700; }
.verdict { border-left:4px solid #B18A50; padding:12px 16px; background:#F0E8D8; border-radius:0 9px 9px 0; }
.small-note { color:#77756C; font-size:.82rem; }
div[data-testid="stDataFrame"] { border:1px solid #D9C9AC; border-radius:10px; overflow:hidden; }
</style>
""", unsafe_allow_html=True)


def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            initial_investment REAL NOT NULL,
            discount_rate REAL NOT NULL,
            duration INTEGER NOT NULL,
            cashflows TEXT NOT NULL,
            npv REAL,
            irr REAL,
            payback REAL,
            pi REAL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def metrics(initial, rate_pct, cashflows):
    """Cashflows are annual net cash flows after Year 0."""
    rate = rate_pct / 100.0
    series = [-float(initial)] + [float(x) for x in cashflows]
    npv_value = float(npf.npv(rate, series))
    try:
        irr_raw = npf.irr(series)
        irr_value = float(irr_raw * 100) if np.isfinite(irr_raw) else None
    except Exception:
        irr_value = None

    cumulative = -float(initial)
    payback = None
    for year, cf in enumerate(cashflows, start=1):
        previous = cumulative
        cumulative += float(cf)
        if cumulative >= 0 and cf > 0:
            payback = (year - 1) + abs(previous) / float(cf)
            break

    pv_positive = sum(max(float(cf), 0) / ((1 + rate) ** year)
                      for year, cf in enumerate(cashflows, start=1))
    pv_later_negative = sum(abs(min(float(cf), 0)) / ((1 + rate) ** year)
                            for year, cf in enumerate(cashflows, start=1))
    denominator = float(initial) + pv_later_negative
    pi_value = pv_positive / denominator if denominator > 0 else None
    return npv_value, irr_value, payback, pi_value


def money(x, currency):
    return f"{currency} {x:,.2f}"


def load_projects():
    conn = db()
    rows = conn.execute("SELECT id,name,category,initial_investment,discount_rate,duration,cashflows,npv,irr,payback,pi,created_at FROM projects ORDER BY id DESC").fetchall()
    conn.close()
    cols = ["id","name","category","initial","rate","duration","cashflows","npv","irr","payback","pi","created"]
    return [dict(zip(cols, r)) for r in rows]


def save_project(name, category, initial, rate, cashflows, result):
    conn = db()
    conn.execute(
        "INSERT INTO projects (name,category,initial_investment,discount_rate,duration,cashflows,npv,irr,payback,pi,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (name, category, initial, rate, len(cashflows), json.dumps(cashflows),
         result[0], result[1], result[2], result[3], datetime.now().isoformat(timespec="seconds"))
    )
    conn.commit()
    conn.close()


def make_excel(project, cashflows, result, currency):
    initial, rate = project["initial"], project["rate"]
    rows = [{"Year": 0, "Cash Inflow": 0, "Cash Outflow": initial,
             "Net Cash Flow": -initial}]
    for year, cf in enumerate(cashflows, start=1):
        rows.append({"Year": year, "Cash Inflow": max(cf, 0),
                     "Cash Outflow": max(-cf, 0), "Net Cash Flow": cf})
    flow_df = pd.DataFrame(rows)
    summary = pd.DataFrame([
        ["Project", project["name"]],
        ["Category", project["category"]],
        ["Initial investment", initial],
        ["Discount rate (%)", rate],
        ["NPV", result[0]],
        ["IRR (%)", result[1]],
        ["Payback period (years)", result[2]],
        ["Profitability Index", result[3]],
        ["Currency", currency],
    ], columns=["Measure", "Value"])
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Investment Summary", index=False)
        flow_df.to_excel(writer, sheet_name="Cash Flow Forecast", index=False)
    output.seek(0)
    return output


# Sidebar navigation
with st.sidebar:
    st.markdown("<div class='eyebrow'>An investment journal</div>", unsafe_allow_html=True)
    st.markdown("<h1 style='font-family:Playfair Display;color:#315C49;font-size:2.2rem;margin-bottom:0'>VENTURA</h1>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:.78rem;letter-spacing:.12em;color:#8B704B'>KNOW BEFORE YOU INVEST</div>", unsafe_allow_html=True)
    st.markdown("---")
    page = st.radio("THE LEDGER", [
        "Welcome", "Dashboard", "Investment Builder", "What-If Laboratory",
        "Compare Investments", "Reports & Data"
    ], label_visibility="visible")
    st.markdown("---")
    currency = st.selectbox("Display currency", ["PKR", "USD", "GBP", "AED", "EUR"], index=0)
    st.caption("VENTURA · Educational prototype")
    st.caption("Your saved projects stay in a local SQLite database.")

projects = load_projects()

# Welcome page
if page == "Welcome":
    st.markdown("""
    <div class="hero">
      <div class="ornament">✦ &nbsp; THE ART OF INFORMED DECISIONS &nbsp; ✦</div>
      <h1>VENTURA</h1>
      <p style="font-family:Playfair Display;font-size:1.35rem;margin:.25rem 0 .6rem">Know Before You Invest.</p>
      <p>A thoughtful space to forecast, evaluate and compare the financial future of your next venture. Bring your assumptions; let the numbers tell their story.</p>
      <div class="ornament">❧ &nbsp; VENTURE + FUTURE &nbsp; ❧</div>
    </div>
    """, unsafe_allow_html=True)
    st.write("")
    c1,c2,c3 = st.columns(3)
    with c1:
        st.markdown("<div class='panel'><div class='section-kicker'>01 · Forecast</div><h3>Map the years ahead</h3><p>Build annual cash-flow forecasts with inflows, outflows and net cash flows.</p></div>", unsafe_allow_html=True)
    with c2:
        st.markdown("<div class='panel'><div class='section-kicker'>02 · Evaluate</div><h3>Understand the value</h3><p>Calculate NPV, IRR, payback period and profitability index.</p></div>", unsafe_allow_html=True)
    with c3:
        st.markdown("<div class='panel'><div class='section-kicker'>03 · Compare</div><h3>Choose with clarity</h3><p>Test alternative assumptions and compare saved opportunities.</p></div>", unsafe_allow_html=True)
    st.write("")
    st.markdown("### Begin with a clear picture")
    st.write("Create an investment profile, enter expected yearly cash flows, and let VENTURA calculate the measures that support a more informed review.")
    if st.button("Create your first investment →", type="primary"):
        st.session_state["go_builder"] = True
        st.rerun()
    st.markdown("<p class='small-note'>Inspired by the elegance of old-world ledgers and the practical mathematics of modern investment appraisal.</p>", unsafe_allow_html=True)

# Dashboard
elif page == "Dashboard":
    st.markdown("<div class='eyebrow'>Your portfolio at a glance</div>", unsafe_allow_html=True)
    st.title("The Investment Dashboard")
    if not projects:
        st.info("Your ledger is waiting for its first project. Start by creating an investment profile.")
        st.stop()
    total = len(projects)
    positive = sum(1 for p in projects if p["npv"] is not None and p["npv"] > 0)
    best = max(projects, key=lambda p: p["npv"] if p["npv"] is not None else -float("inf"))
    a,b,c = st.columns(3)
    a.metric("Projects recorded", total)
    b.metric("Positive NPV projects", positive)
    c.metric("Highest NPV", money(best["npv"], currency), help=best["name"])
    st.markdown("### Your saved opportunities")
    view = pd.DataFrame([{
        "Project": p["name"], "Category": p["category"],
        "Initial investment": p["initial"], "NPV": p["npv"],
        "IRR (%)": p["irr"], "Payback (years)": p["payback"],
        "PI": p["pi"]
    } for p in projects])
    st.dataframe(view, use_container_width=True, hide_index=True)
    fig = px.bar(view, x="Project", y="NPV", title="Net present value by project",
                 color_discrete_sequence=[EMERALD])
    fig.update_layout(paper_bgcolor=WHITE, plot_bgcolor=WHITE, font_color=INK)
    st.plotly_chart(fig, use_container_width=True)

# Builder
elif page == "Investment Builder":
    st.markdown("<div class='eyebrow'>Module 01 · Profile & forecast</div>", unsafe_allow_html=True)
    st.title("Build an Investment Profile")
    st.write("Start with the project assumptions. Enter expected cash inflows and outflows for each year.")
    with st.form("investment_form"):
        left,right = st.columns(2)
        with left:
            name = st.text_input("Project name", placeholder="e.g. The Courtyard Café")
            category = st.selectbox("Project category", ["Business expansion","New business","Equipment / machinery","Retail","Hospitality","Other"])
            initial = st.number_input(f"Initial investment ({currency})", min_value=0.0, value=500000.0, step=10000.0)
        with right:
            duration = st.number_input("Project duration (years)", min_value=1, max_value=20, value=5, step=1)
            rate = st.number_input("Required rate of return / discount rate (%)", min_value=0.0, max_value=100.0, value=12.0, step=0.5)
            st.caption("Assumption: annual cash flows arrive at the end of each year.")
        st.markdown("#### Annual cash-flow assumptions")
        st.caption("Enter positive amounts in the inflow and outflow fields. VENTURA calculates net cash flow as inflow minus outflow.")
        inflows, outflows = [], []
        for year in range(1, int(duration)+1):
            x,y = st.columns(2)
            with x:
                inf = st.number_input(f"Year {year} · Cash inflow ({currency})", min_value=0.0, value=180000.0, step=5000.0, key=f"in_{year}")
            with y:
                outf = st.number_input(f"Year {year} · Cash outflow ({currency})", min_value=0.0, value=30000.0, step=5000.0, key=f"out_{year}")
            inflows.append(inf)
            outflows.append(outf)
        submitted = st.form_submit_button("Calculate investment results ✦", type="primary", use_container_width=True)

    if submitted:
        if not name.strip():
            st.error("Please enter a project name before calculating.")
        elif initial <= 0:
            st.error("Initial investment must be greater than zero.")
        else:
            net = [a-b for a,b in zip(inflows,outflows)]
            result = metrics(initial, rate, net)
            st.session_state["last_analysis"] = {
                "name":name.strip(),"category":category,"initial":initial,"rate":rate,
                "cashflows":net,"inflows":inflows,"outflows":outflows,"result":result,
                "currency":currency
            }

    analysis = st.session_state.get("last_analysis")
    if analysis:
        st.markdown("---")
        st.markdown("### Your investment evaluation")
        result = analysis["result"]
        m1,m2,m3,m4 = st.columns(4)
        m1.metric("Net Present Value", money(result[0], currency))
        m2.metric("Internal Rate of Return", f"{result[1]:.2f}%" if result[1] is not None else "Not available")
        m3.metric("Payback Period", f"{result[2]:.2f} years" if result[2] is not None else "Not recovered")
        m4.metric("Profitability Index", f"{result[3]:.3f}" if result[3] is not None else "Not available")
        if result[0] > 0:
            st.markdown("<div class='verdict'><b>Positive NPV:</b> Based on the assumptions entered, the project is estimated to create value at the selected discount rate. Review the other measures and assumptions before deciding.</div>", unsafe_allow_html=True)
        elif result[0] < 0:
            st.markdown("<div class='verdict'><b>Negative NPV:</b> Based on the assumptions entered, the project does not meet the selected required return. Consider revisiting the assumptions.</div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='verdict'><b>NPV is approximately zero:</b> The project is estimated to earn approximately the required rate of return.</div>", unsafe_allow_html=True)

        years = list(range(0,len(analysis["cashflows"])+1))
        vals = [-analysis["initial"]] + analysis["cashflows"]
        chart_df = pd.DataFrame({"Year":years,"Net cash flow":vals})
        fig = px.bar(chart_df, x="Year", y="Net cash flow", title="Annual net cash-flow forecast",
                     color="Net cash flow", color_continuous_scale=["#9A5960","#D8C49E","#315C49"])
        fig.update_layout(paper_bgcolor=WHITE,plot_bgcolor=WHITE,font_color=INK,coloraxis_showscale=False)
        st.plotly_chart(fig,use_container_width=True)
        table = pd.DataFrame({
            "Year":years,
            "Cash inflow":[0]+analysis["inflows"],
            "Cash outflow":[analysis["initial"]]+analysis["outflows"],
            "Net cash flow":vals
        })
        st.dataframe(table,use_container_width=True,hide_index=True)
        col1,col2 = st.columns(2)
        with col1:
            if st.button("Save this project to my ledger", type="primary"):
                save_project(analysis["name"],analysis["category"],analysis["initial"],analysis["rate"],analysis["cashflows"],analysis["result"])
                st.success("Project saved successfully in your local VENTURA database.")
                st.rerun()
        with col2:
            excel_project = {"name":analysis["name"],"category":analysis["category"],"initial":analysis["initial"],"rate":analysis["rate"]}
            excel = make_excel(excel_project,analysis["cashflows"],analysis["result"],currency)
            st.download_button("Download Excel report",data=excel,file_name=f"ventura_{analysis['name'].replace(' ','_')}.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# What-if lab
elif page == "What-If Laboratory":
    st.markdown("<div class='eyebrow'>Module 02 · Sensitivity & scenarios</div>", unsafe_allow_html=True)
    st.title("The What-If Laboratory")
    st.write("Explore how a change in expected cash flows or the required return changes the investment result.")
    if not projects:
        st.info("Save an investment first in the Investment Builder to run scenarios.")
        st.stop()
    chosen = st.selectbox("Choose a saved investment",projects,format_func=lambda p:f"{p['name']} · NPV {money(p['npv'],currency)}")
    base_flows = json.loads(chosen["cashflows"])
    st.markdown("#### Adjust the assumptions")
    x,y,z = st.columns(3)
    revenue_change = x.slider("Change in annual net cash flow (%)",-50,50,0,5)
    rate_change = y.slider("Change in discount rate (percentage points)",-10.0,10.0,0.0,0.5)
    expense_shock = z.slider("Additional annual expense (%)",0,50,0,5)
    adjusted = [cf*(1+revenue_change/100)-chosen["initial"]*0.0 for cf in base_flows]
    # Expense shock is modelled as a percentage of the absolute annual positive cash flow.
    adjusted = [cf - max(cf,0)*expense_shock/100 for cf in adjusted]
    new_rate = max(0,chosen["rate"]+rate_change)
    original = metrics(chosen["initial"],chosen["rate"],base_flows)
    scenario = metrics(chosen["initial"],new_rate,adjusted)
    a,b,c,d = st.columns(4)
    a.metric("Scenario NPV",money(scenario[0],currency),f"{scenario[0]-original[0]:,.2f}")
    b.metric("Scenario IRR",f"{scenario[1]:.2f}%" if scenario[1] is not None else "N/A")
    c.metric("Scenario payback",f"{scenario[2]:.2f} years" if scenario[2] is not None else "Not recovered")
    d.metric("Scenario PI",f"{scenario[3]:.3f}" if scenario[3] is not None else "N/A")
    scenario_df = pd.DataFrame({
        "Year":range(1,len(base_flows)+1),
        "Original net cash flow":base_flows,
        "Scenario net cash flow":adjusted
    })
    fig = go.Figure()
    fig.add_trace(go.Bar(x=scenario_df["Year"],y=scenario_df["Original net cash flow"],name="Original",marker_color=GOLD))
    fig.add_trace(go.Bar(x=scenario_df["Year"],y=scenario_df["Scenario net cash flow"],name="Scenario",marker_color=EMERALD))
    fig.update_layout(barmode="group",title="Original vs scenario cash flows",paper_bgcolor=WHITE,plot_bgcolor=WHITE,font_color=INK)
    st.plotly_chart(fig,use_container_width=True)
    st.dataframe(scenario_df,use_container_width=True,hide_index=True)
    st.caption("Scenario results are recalculated estimates. The expense shock is applied to positive annual net cash flow as a simplified modelling assumption.")

# Compare
elif page == "Compare Investments":
    st.markdown("<div class='eyebrow'>Module 03 · Opportunity review</div>", unsafe_allow_html=True)
    st.title("Compare Investments")
    if len(projects) < 2:
        st.info("Save at least two investment projects to compare them here.")
        st.stop()
    labels = [f"{p['name']} (ID {p['id']})" for p in projects]
    selected_labels = st.multiselect("Select projects to compare",labels,default=labels[:min(3,len(labels))])
    selected = [p for p,l in zip(projects,labels) if l in selected_labels]
    if selected:
        df = pd.DataFrame([{
            "Project":p["name"],"Initial investment":p["initial"],"Discount rate (%)":p["rate"],
            "NPV":p["npv"],"IRR (%)":p["irr"],"Payback (years)":p["payback"],"PI":p["pi"]
        } for p in selected])
        st.dataframe(df,use_container_width=True,hide_index=True)
        fig = px.bar(df,x="Project",y="NPV",color="Project",title="NPV comparison")
        fig.update_layout(paper_bgcolor=WHITE,plot_bgcolor=WHITE,font_color=INK,showlegend=False)
        st.plotly_chart(fig,use_container_width=True)
        st.caption("NPV is treated as the primary value-creation measure in this project. Compare all measures and ensure assumptions are consistent.")

# Reports & data
elif page == "Reports & Data":
    st.markdown("<div class='eyebrow'>Module 04 · Records & exports</div>", unsafe_allow_html=True)
    st.title("Reports & Data")
    st.write("Your saved investment profiles are stored in a local SQLite database on this computer.")
    if not projects:
        st.info("No saved projects yet. Create and save an analysis in Investment Builder.")
        st.stop()
    rows = []
    for p in projects:
        rows.append({
            "Project":p["name"],"Category":p["category"],"Initial investment":p["initial"],
            "Discount rate (%)":p["rate"],"Duration (years)":p["duration"],
            "NPV":p["npv"],"IRR (%)":p["irr"],"Payback (years)":p["payback"],"PI":p["pi"],
            "Created":p["created"]
        })
    report_df = pd.DataFrame(rows)
    st.dataframe(report_df,use_container_width=True,hide_index=True)
    csv = report_df.to_csv(index=False).encode("utf-8")
    st.download_button("Download portfolio CSV",data=csv,file_name="ventura_portfolio.csv",mime="text/csv")
    st.markdown("#### Export an individual Excel report")
    choice = st.selectbox("Choose a project",projects,format_func=lambda p:p["name"])
    cashflows = json.loads(choice["cashflows"])
    result = (choice["npv"],choice["irr"],choice["payback"],choice["pi"])
    project_data = {"name":choice["name"],"category":choice["category"],"initial":choice["initial"],"rate":choice["rate"]}
    excel = make_excel(project_data,cashflows,result,currency)
    st.download_button("Download selected project as Excel",data=excel,file_name=f"ventura_{choice['name'].replace(' ','_')}.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.markdown("---")
    st.markdown("#### Remove a saved record")
    delete_choice = st.selectbox("Select a project to delete",projects,key="delete_project",format_func=lambda p:f"{p['name']} · ID {p['id']}")
    confirm = st.checkbox("I understand this permanently deletes the selected local record.")
    if st.button("Delete selected project",disabled=not confirm):
        conn=db()
        conn.execute("DELETE FROM projects WHERE id=?",(delete_choice["id"],))
        conn.commit()
        conn.close()
        st.success("Selected record deleted.")
        st.rerun()

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#8B806E;font-size:.76rem;letter-spacing:.08em'>"
    "VENTURA &nbsp; ✦ &nbsp; VENTURE + FUTURE &nbsp; ✦ &nbsp; KNOW BEFORE YOU INVEST"
    "<br><span style='font-size:.68rem'>An educational decision-support prototype · Estimates depend on user-entered assumptions</span>"
    "</div>", unsafe_allow_html=True
)
