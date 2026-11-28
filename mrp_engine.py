"""
MRP Engine — time-phased net requirements logic.

For each part:
  Gross Requirement (week W) = qty_per_unit × units_planned(W)
  Projected On Hand (W)      = POH(W-1) + Scheduled Receipts(W) - GR(W)
  Net Requirement (W)        = max(0, Safety Stock - POH(W))
  Planned Order Receipt (W)  = ceil(NR / lot_size) * lot_size
  Planned Order Release (W)  = POR Receipt shifted back by lead_time_wks
"""

import math
import pandas as pd
import numpy as np
from data import get_bom, get_inventory, get_production_schedule


def run_mrp(
    schedule_override: list = None,
    lead_time_overrides: dict = None,
    start_week: int = 1,
) -> dict:
    """
    Returns:
        {
          "schedule": DataFrame,
          "mrp_table": DataFrame (long: part × week with all MRP fields),
          "shortage_summary": DataFrame,
          "excess_summary": DataFrame,
          "ctb": DataFrame (clear-to-build by week),
        }
    """
    bom = get_bom()
    inv = get_inventory()
    schedule = get_production_schedule(start_week=start_week, units_override=schedule_override)

    # Apply lead time overrides (sensitivity analysis)
    if lead_time_overrides:
        for pn, lt in lead_time_overrides.items():
            bom.loc[bom.part_number == pn, "lead_time_wks"] = lt

    bom = bom.merge(inv, on="part_number", how="left")
    bom["on_hand"] = bom["on_hand"].fillna(0).astype(int)

    weeks = schedule["week"].tolist()
    demand = schedule["units_planned"].tolist()
    n = len(weeks)

    rows = []
    shortage_rows = []
    excess_rows = []

    for _, part in bom.iterrows():
        poh = part["on_hand"]
        pn = part["part_number"]
        lt = int(part["lead_time_wks"])
        ss = int(part["safety_stock"])
        ls = int(part["lot_size"])
        qpu = int(part["qty_per_unit"])

        planned_receipts = {}  # week_index → qty

        week_data = []
        for i, (wk, units) in enumerate(zip(weeks, demand)):
            gr = qpu * units
            # Apply any planned receipt for this week
            receipt = planned_receipts.get(i, 0)
            poh_before = poh
            poh = poh + receipt - gr

            nr = max(0, ss - poh)
            planned_order = 0
            if nr > 0:
                planned_order = math.ceil(nr / ls) * ls
                # Schedule the receipt at the right week
                receipt_week = i
                release_week = i - lt
                planned_receipts[receipt_week] = planned_receipts.get(receipt_week, 0) + planned_order
                poh += planned_order

            status = "OK"
            if poh < 0:
                status = "SHORT"
            elif poh > ss * 3 and i > 0:
                status = "EXCESS"

            week_data.append({
                "part_number": pn,
                "description": part["description"],
                "category": part["category"],
                "supplier": part["supplier"],
                "lead_time_wks": lt,
                "safety_stock": ss,
                "lot_size": ls,
                "unit_cost": part["unit_cost"],
                "week": wk,
                "week_idx": i,
                "gross_req": gr,
                "scheduled_receipt": receipt,
                "poh_before": poh_before,
                "proj_on_hand": poh,
                "net_req": nr,
                "planned_order_receipt": planned_order,
                "planned_order_release": weeks[i - lt] if (i - lt) >= 0 else f"Already past",
                "status": status,
            })

        rows.extend(week_data)

        # Shortage summary
        shorts = [d for d in week_data if d["proj_on_hand"] < 0]
        if shorts:
            first_short = shorts[0]
            shortage_rows.append({
                "part_number": pn,
                "description": part["description"],
                "category": part["category"],
                "supplier": part["supplier"],
                "lead_time_wks": lt,
                "first_short_week": first_short["week"],
                "peak_shortage": abs(min(d["proj_on_hand"] for d in shorts)),
                "weeks_at_risk": len(shorts),
                "unit_cost": part["unit_cost"],
                "risk_$": abs(min(d["proj_on_hand"] for d in shorts)) * part["unit_cost"],
            })

        # Excess summary (last week)
        last = week_data[-1]
        excess_above_ss = last["proj_on_hand"] - ss
        if excess_above_ss > ls * 2:
            excess_rows.append({
                "part_number": pn,
                "description": part["description"],
                "category": part["category"],
                "supplier": part["supplier"],
                "excess_qty": excess_above_ss,
                "unit_cost": part["unit_cost"],
                "excess_$": excess_above_ss * part["unit_cost"],
            })

    mrp_table = pd.DataFrame(rows)

    shortage_summary = pd.DataFrame(shortage_rows).sort_values("first_short_week") if shortage_rows else pd.DataFrame()
    excess_summary = pd.DataFrame(excess_rows).sort_values("excess_$", ascending=False) if excess_rows else pd.DataFrame()

    # Clear-to-build: for each week, how many units can we build given on-hand?
    ctb_rows = []
    for i, (wk, units) in enumerate(zip(weeks, demand)):
        week_mrp = mrp_table[mrp_table.week_idx == i]
        ctb_units = units
        limiting_parts = []
        for _, row in week_mrp.iterrows():
            qpu = row["gross_req"] // units if units > 0 else 1
            if qpu == 0:
                continue
            buildable = int(row["poh_before"] // qpu) if qpu > 0 else units
            if buildable < ctb_units:
                ctb_units = buildable
                limiting_parts.append(row["part_number"])
        ctb_rows.append({
            "week": wk,
            "planned": units,
            "ctb": min(ctb_units, units),
            "shortfall": max(0, units - ctb_units),
            "limiting_parts": ", ".join(limiting_parts[:3]) if limiting_parts else "—",
        })

    ctb = pd.DataFrame(ctb_rows)

    return {
        "schedule": schedule,
        "mrp_table": mrp_table,
        "shortage_summary": shortage_summary,
        "excess_summary": excess_summary,
        "ctb": ctb,
        "bom": bom,
    }
