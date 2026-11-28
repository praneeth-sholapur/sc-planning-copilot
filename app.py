import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import anthropic
import os
import json

from data import get_bom, get_supplier_otd
from mrp_engine import run_mrp

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SC Planning Copilot | NEO Robot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Theme colors ──────────────────────────────────────────────────────────────
RED    = "#EF4444"
AMBER  = "#F59E0B"
GREEN  = "#10B981"
BLUE   = "#3B82F6"
PURPLE = "#8B5CF6"
GRAY   = "#6B7280"
BG     = "#0F172A"
CARD   = "#1E293B"
BORDER = "#334155"

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  [data-testid="stAppViewContainer"] { background: #0F172A; }
  [data-testid="stSidebar"] { background: #1E293B; border-right: 1px solid #334155; }
  h1,h2,h3,h4 { color: #F1F5F9; }
  p, li, label { color: #CBD5E1; }
  .stMetric label { color: #94A3B8 !important; }
  .stMetric [data-testid="stMetricValue"] { color: #F1F5F9 !important; font-size: 1.6rem !important; }
  .stMetric [data-testid="stMetricDelta"] { font-size: 0.85rem !important; }
  div[data-testid="stDataFrame"] { border: 1px solid #334155; border-radius: 8px; }
  .block-container { padding-top: 1.5rem; }
  .stTabs [data-baseweb="tab"] { color: #94A3B8; }
  .stTabs [aria-selected="true"] { color: #3B82F6 !important; border-bottom-color: #3B82F6 !important; }
  .chip-short  { background:#7F1D1D; color:#FCA5A5; padding:2px 8px; border-radius:12px; font-size:12px; }
  .chip-ok     { background:#064E3B; color:#6EE7B7; padding:2px 8px; border-radius:12px; font-size:12px; }
  .chip-excess { background:#78350F; color:#FCD34D; padding:2px 8px; border-radius:12px; font-size:12px; }
  [data-testid="stChatMessage"] { background: #1E293B; border: 1px solid #334155; border-radius: 10px; margin-bottom: 8px; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🤖 NEO Supply Chain\n**Planning Copilot**")
    st.markdown("---")

    st.markdown("### Production Schedule")
    default_schedule = [2, 3, 4, 5, 6, 8, 8, 10, 10, 12, 12, 15]
    schedule_input = st.text_input(
        "Weekly units (comma-separated, 12 weeks)",
        value=",".join(map(str, default_schedule)),
        help="Edit to simulate different ramp scenarios"
    )
    try:
        schedule = [int(x.strip()) for x in schedule_input.split(",")]
        if len(schedule) != 12:
            st.error("Enter exactly 12 values.")
            schedule = default_schedule
    except Exception:
        st.error("Invalid format. Using default.")
        schedule = default_schedule

    st.markdown("### Lead Time Sensitivity")
    st.caption("Override lead times to model supplier risk")
    bom_df = get_bom()
    lt_overrides = {}
    with st.expander("Adjust lead times"):
        high_risk_parts = ["SEN-001", "HW-003", "BAT-001", "ACT-001"]
        for pn in high_risk_parts:
            row = bom_df[bom_df.part_number == pn].iloc[0]
            new_lt = st.number_input(
                f"{pn} — {row['description'][:30]}",
                min_value=1, max_value=52,
                value=int(row["lead_time_wks"]),
                key=f"lt_{pn}"
            )
            if new_lt != int(row["lead_time_wks"]):
                lt_overrides[pn] = new_lt

    st.markdown("---")
    api_key = st.text_input("Anthropic API Key", type="password",
                            value=os.environ.get("ANTHROPIC_API_KEY", ""),
                            help="Required for the AI Copilot tab")
    st.caption("🔒 Key is not stored or logged")
    st.markdown("---")
    st.caption("Built by Praneeth Sholapur · 2024")

# ── Run MRP ───────────────────────────────────────────────────────────────────
result = run_mrp(schedule_override=schedule, lead_time_overrides=lt_overrides)
mrp    = result["mrp_table"]
shorts = result["shortage_summary"]
excess = result["excess_summary"]
ctb    = result["ctb"]
sched  = result["schedule"]

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("# 🤖 NEO Robot · Supply Chain Planning Copilot")
st.caption("Simulated MRP for a 30-part humanoid robot BOM · 12-week production ramp")
st.markdown("---")

# ── KPI strip ─────────────────────────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)
total_units = sum(schedule)
short_parts = len(shorts)
weeks_at_risk = int(shorts["weeks_at_risk"].sum()) if not shorts.empty else 0
excess_exposure = int(excess["excess_$"].sum()) if not excess.empty else 0
avg_ctb_pct = int((ctb["ctb"] / ctb["planned"].replace(0,1)).mean() * 100)

k1.metric("Total Units (12 wks)", f"{total_units}", help="Planned production")
k2.metric("Parts at Shortage Risk", f"{short_parts}", delta=f"-{short_parts} need action" if short_parts else "✓ Clear", delta_color="inverse")
k3.metric("Weeks at Risk", f"{weeks_at_risk}", delta_color="inverse")
k4.metric("Excess Exposure", f"${excess_exposure:,}", help="Inventory value above 3× safety stock")
k5.metric("Avg Clear-to-Build", f"{avg_ctb_pct}%", delta_color="normal")

st.markdown("---")

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(["📋 MRP Plan", "🚨 Shortages & CTB", "📦 Inventory Health", "🤖 AI Copilot"])

# ════════════════════════════════════════════════════════════════════════════════
# TAB 1 — MRP PLAN
# ════════════════════════════════════════════════════════════════════════════════
with tab1:
    st.subheader("Time-Phased MRP Plan")
    st.caption("Gross requirements, projected on-hand, and planned orders by part and week")

    # Pivot: proj_on_hand by part × week
    col_left, col_right = st.columns([1, 3])
    with col_left:
        cats = ["All"] + sorted(mrp["category"].unique().tolist())
        cat_filter = st.selectbox("Filter by category", cats)
        status_filter = st.multiselect("Status filter", ["OK", "SHORT", "EXCESS"], default=["OK","SHORT","EXCESS"])

    filtered = mrp.copy()
    if cat_filter != "All":
        filtered = filtered[filtered.category == cat_filter]
    filtered = filtered[filtered.status.isin(status_filter)]

    pivot = filtered.pivot_table(
        index=["part_number","description","category","supplier"],
        columns="week", values="proj_on_hand", aggfunc="first"
    ).reset_index()

    week_cols = [c for c in pivot.columns if c.startswith("Wk")]

    def color_poh(val):
        if pd.isna(val): return ""
        if val < 0: return f"background-color: #7F1D1D; color: #FCA5A5"
        if val < 5: return f"background-color: #78350F; color: #FCD34D"
        return f"background-color: #064E3B; color: #6EE7B7"

    styled = pivot.style.applymap(color_poh, subset=week_cols).format(
        {c: "{:.0f}" for c in week_cols}
    )
    st.dataframe(styled, use_container_width=True, height=500)

    # Production schedule bar
    st.subheader("Production Schedule")
    fig_sched = px.bar(sched, x="week", y="units_planned", color_discrete_sequence=[BLUE])
    fig_sched.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#CBD5E1", xaxis_title="", yaxis_title="NEO Units Planned",
        height=250, margin=dict(t=10, b=10)
    )
    fig_sched.update_xaxes(gridcolor=BORDER)
    fig_sched.update_yaxes(gridcolor=BORDER)
    st.plotly_chart(fig_sched, use_container_width=True)

# ════════════════════════════════════════════════════════════════════════════════
# TAB 2 — SHORTAGES & CTB
# ════════════════════════════════════════════════════════════════════════════════
with tab2:
    col_a, col_b = st.columns([1, 1])

    with col_a:
        st.subheader("🚨 Shortage Risk Parts")
        if shorts.empty:
            st.success("No shortages detected across the planning horizon.")
        else:
            st.error(f"{len(shorts)} parts at shortage risk — action required")
            display_shorts = shorts[["part_number","description","supplier","lead_time_wks",
                                     "first_short_week","peak_shortage","weeks_at_risk","risk_$"]].copy()
            display_shorts["risk_$"] = display_shorts["risk_$"].apply(lambda x: f"${x:,.0f}")
            display_shorts.columns = ["Part","Description","Supplier","Lead Time (wks)",
                                       "First Short Week","Peak Short Qty","Weeks at Risk","Risk $"]
            st.dataframe(display_shorts, use_container_width=True, hide_index=True)

            # Shortage waterfall
            fig_short = px.bar(
                shorts.head(10), x="part_number", y="peak_shortage",
                color="weeks_at_risk", color_continuous_scale="Reds",
                labels={"peak_shortage": "Peak Shortage Qty", "part_number": "Part"},
                title="Top 10 Shortage Exposures"
            )
            fig_short.update_layout(
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font_color="#CBD5E1", height=320, margin=dict(t=40, b=10)
            )
            fig_short.update_xaxes(gridcolor=BORDER)
            fig_short.update_yaxes(gridcolor=BORDER)
            st.plotly_chart(fig_short, use_container_width=True)

    with col_b:
        st.subheader("✅ Clear-to-Build by Week")
        fig_ctb = go.Figure()
        fig_ctb.add_trace(go.Bar(
            x=ctb["week"], y=ctb["planned"],
            name="Planned", marker_color=BLUE, opacity=0.5
        ))
        fig_ctb.add_trace(go.Bar(
            x=ctb["week"], y=ctb["ctb"],
            name="Clear-to-Build", marker_color=GREEN
        ))
        fig_ctb.update_layout(
            barmode="overlay",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#CBD5E1", height=320, margin=dict(t=10, b=10),
            legend=dict(bgcolor="rgba(0,0,0,0)")
        )
        fig_ctb.update_xaxes(gridcolor=BORDER)
        fig_ctb.update_yaxes(gridcolor=BORDER, title="Units")
        st.plotly_chart(fig_ctb, use_container_width=True)

        st.caption("**Limiting parts by week**")
        ctb_display = ctb[["week","planned","ctb","shortfall","limiting_parts"]].copy()
        ctb_display.columns = ["Week","Planned","CTB","Shortfall","Limiting Parts"]
        st.dataframe(ctb_display, use_container_width=True, hide_index=True, height=280)

    # Lead time risk heatmap
    st.subheader("🕐 Lead Time Risk Map")
    lt_data = get_bom()[["part_number","description","category","lead_time_wks"]].copy()
    lt_data = lt_data.sort_values("lead_time_wks", ascending=False)
    fig_lt = px.bar(
        lt_data.head(15), x="lead_time_wks", y="part_number",
        color="lead_time_wks", color_continuous_scale="RdYlGn_r",
        orientation="h",
        hover_data=["description","category"],
        labels={"lead_time_wks": "Lead Time (wks)", "part_number": "Part"}
    )
    fig_lt.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#CBD5E1", height=380, margin=dict(t=10, b=10),
        yaxis={"categoryorder": "total ascending"}
    )
    fig_lt.update_xaxes(gridcolor=BORDER)
    fig_lt.update_yaxes(gridcolor=BORDER)
    st.plotly_chart(fig_lt, use_container_width=True)

# ════════════════════════════════════════════════════════════════════════════════
# TAB 3 — INVENTORY HEALTH
# ════════════════════════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Inventory Health Dashboard")

    bom_inv = result["bom"].copy()
    bom_inv["inventory_value"] = bom_inv["on_hand"] * bom_inv["unit_cost"]
    bom_inv["days_of_supply"] = (bom_inv["on_hand"] / bom_inv["qty_per_unit"].replace(0,1) /
                                  (sum(schedule)/84)).round(1)  # 84 days = 12 weeks

    col1, col2 = st.columns([1, 1])

    with col1:
        # Inventory value by category (treemap)
        cat_inv = bom_inv.groupby("category")["inventory_value"].sum().reset_index()
        fig_tree = px.treemap(
            cat_inv, path=["category"], values="inventory_value",
            color="inventory_value", color_continuous_scale="Blues",
            title="Inventory Value by Category ($)"
        )
        fig_tree.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", font_color="#CBD5E1",
            height=350, margin=dict(t=40, b=10)
        )
        st.plotly_chart(fig_tree, use_container_width=True)

    with col2:
        # Days of supply scatter
        fig_dos = px.scatter(
            bom_inv, x="lead_time_wks", y="days_of_supply",
            color="category", size="inventory_value",
            hover_data=["part_number","description","on_hand"],
            title="Days of Supply vs Lead Time",
            labels={"lead_time_wks": "Lead Time (wks)", "days_of_supply": "Days of Supply"}
        )
        fig_dos.add_hline(y=14, line_dash="dash", line_color=AMBER,
                          annotation_text="2-week target", annotation_font_color=AMBER)
        fig_dos.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#CBD5E1", height=350, margin=dict(t=40, b=10),
            legend=dict(bgcolor="rgba(0,0,0,0)")
        )
        fig_dos.update_xaxes(gridcolor=BORDER)
        fig_dos.update_yaxes(gridcolor=BORDER)
        st.plotly_chart(fig_dos, use_container_width=True)

    # Excess/Obsolete
    if not excess.empty:
        st.subheader("⚠️ Excess / Obsolete Exposure")
        exc_display = excess[["part_number","description","category","supplier","excess_qty","unit_cost","excess_$"]].copy()
        exc_display["excess_$"] = exc_display["excess_$"].apply(lambda x: f"${x:,.0f}")
        exc_display["unit_cost"] = exc_display["unit_cost"].apply(lambda x: f"${x:,.0f}")
        st.dataframe(exc_display, use_container_width=True, hide_index=True)

    # Supplier OTD
    st.subheader("📊 Supplier OTD — Trailing 8 Weeks")
    otd_df = get_supplier_otd()
    otd_pivot = otd_df.pivot(index="supplier", columns="week", values="otd_pct")
    week_order = [f"Wk {i}" for i in range(-7, 1)]
    otd_pivot = otd_pivot[[c for c in week_order if c in otd_pivot.columns]]
    avg_otd = otd_pivot.mean(axis=1).round(1)
    otd_pivot.insert(0, "Avg OTD %", avg_otd)
    otd_pivot = otd_pivot.sort_values("Avg OTD %")

    def color_otd(val):
        if pd.isna(val) or not isinstance(val, (int, float)): return ""
        if val < 80: return "background-color: #7F1D1D; color: #FCA5A5"
        if val < 90: return "background-color: #78350F; color: #FCD34D"
        return "background-color: #064E3B; color: #6EE7B7"

    styled_otd = otd_pivot.style.applymap(color_otd)
    st.dataframe(styled_otd, use_container_width=True, height=460)

# ════════════════════════════════════════════════════════════════════════════════
# TAB 4 — AI COPILOT
# ════════════════════════════════════════════════════════════════════════════════
with tab4:
    st.subheader("🤖 AI Supply Chain Copilot")
    st.caption("Ask anything about the NEO material plan — shortages, risks, what-ifs, supplier issues")

    if not api_key:
        st.warning("Enter your Anthropic API key in the sidebar to enable the AI Copilot.")
    else:
        # Build context snapshot for the LLM
        shortage_ctx = shorts[["part_number","description","supplier","lead_time_wks",
                                "first_short_week","peak_shortage","weeks_at_risk"]].to_dict("records") if not shorts.empty else []
        ctb_ctx = ctb.to_dict("records")
        bom_summary = get_bom()[["part_number","description","category","lead_time_wks",
                                   "safety_stock","lot_size","supplier"]].to_dict("records")

        SYSTEM_PROMPT = f"""You are a supply chain planning expert assistant for a humanoid robotics company called 1X,
helping plan materials for the NEO robot. You have access to the current MRP data:

PRODUCTION SCHEDULE (12 weeks):
{json.dumps(ctb_ctx, indent=2)}

SHORTAGE RISK PARTS:
{json.dumps(shortage_ctx, indent=2)}

BOM SUMMARY (30 parts):
{json.dumps(bom_summary[:15], indent=2)}
...and {len(bom_summary)-15} more parts.

Your role:
- Answer questions about material shortages, lead times, supplier risks, and inventory health
- Provide actionable recommendations: expedite actions, alternate sources, safety stock adjustments
- Explain MRP concepts clearly when asked
- For what-if questions, reason through the impact on the production plan
- Be concise and direct — this is an operational tool, not an essay

Always cite specific part numbers, weeks, and quantities in your answers."""

        # Initialize chat history
        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        # Suggested prompts
        st.markdown("**Suggested questions:**")
        suggestions = [
            "What parts are most at risk of stopping the production line?",
            "If Harmonic Drive LLC slips 4 more weeks, what breaks?",
            "What's my clear-to-build for weeks 8–12?",
            "Which suppliers have the worst OTD and what should I do?",
            "How should I prioritize my expedite list this week?",
        ]
        cols = st.columns(len(suggestions))
        for col, s in zip(cols, suggestions):
            if col.button(s, use_container_width=True):
                st.session_state.chat_history.append({"role": "user", "content": s})

        # Chat display
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # Input
        if prompt := st.chat_input("Ask about the material plan..."):
            st.session_state.chat_history.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                with st.spinner("Analyzing plan..."):
                    try:
                        client = anthropic.Anthropic(api_key=api_key)
                        messages = [{"role": m["role"], "content": m["content"]}
                                    for m in st.session_state.chat_history]
                        response = client.messages.create(
                            model="claude-opus-4-5-20251101",
                            max_tokens=1024,
                            system=SYSTEM_PROMPT,
                            messages=messages,
                        )
                        reply = response.content[0].text
                        st.markdown(reply)
                        st.session_state.chat_history.append({"role": "assistant", "content": reply})
                    except Exception as e:
                        st.error(f"API error: {e}")

        if st.session_state.chat_history:
            if st.button("🗑 Clear chat"):
                st.session_state.chat_history = []
                st.rerun()
