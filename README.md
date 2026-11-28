# 🤖 NEO Robot · SC Planning Copilot

A live MRP and supply chain planning tool built for a 30-part humanoid robot BOM, simulating the planning challenges of a production ramp.

**[Live Demo →](https://sc-planning-copilot.streamlit.app)**

---

## What it does

| Module | Description |
|---|---|
| **MRP Plan** | Time-phased net requirements, projected on-hand, and planned orders across a 12-week ramp |
| **Shortages & CTB** | Clear-to-build by week, shortage risk parts, lead time heatmap |
| **Inventory Health** | Inventory value by category, days of supply vs lead time, supplier OTD heatmap |
| **AI Copilot** | Claude-powered chat: ask about shortages, what-if scenarios, expedite priorities |

## How to run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Set `ANTHROPIC_API_KEY` env var (or enter in sidebar) to enable the AI Copilot tab.

## Stack

- **Python + pandas** — MRP engine, net requirements logic
- **Streamlit** — UI framework
- **Plotly** — interactive charts
- **Claude API (Anthropic)** — AI supply chain chat layer

## Built by

Praneeth Sholapur — Supply Chain Planner with 4+ years in SAP S/4HANA, MRP, NPI planning, and shortage management.
