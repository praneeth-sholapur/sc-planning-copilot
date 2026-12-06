import pandas as pd
import numpy as np

# Note: the BOM, inventory, and supplier data in this file are synthetic demo data.

# ── NEO Robot BOM (30 parts) ──────────────────────────────────────────────────
BOM_DATA = [
    # part_number, description, category, qty_per_unit, lead_time_wks, safety_stock, lot_size, unit_cost, supplier
    ("MOT-001", "Servo Motor - Shoulder Joint", "Motors & Actuators", 2, 10, 20, 10, 480, "Maxon Motor AG"),
    ("MOT-002", "Servo Motor - Elbow Joint",    "Motors & Actuators", 2, 10, 20, 10, 320, "Maxon Motor AG"),
    ("MOT-003", "Servo Motor - Hip Joint",       "Motors & Actuators", 2, 12, 15, 10, 560, "Faulhaber GmbH"),
    ("MOT-004", "Servo Motor - Knee Joint",      "Motors & Actuators", 2, 12, 15, 10, 560, "Faulhaber GmbH"),
    ("MOT-005", "Servo Motor - Ankle Joint",     "Motors & Actuators", 2, 10, 10, 10, 420, "Maxon Motor AG"),
    ("ACT-001", "Linear Actuator - Spine",       "Motors & Actuators", 1, 14, 8,  5,  890, "Thomson Industries"),
    ("ACT-002", "Linear Actuator - Neck",        "Motors & Actuators", 1, 14, 8,  5,  750, "Thomson Industries"),
    ("BAT-001", "Li-Ion Battery Pack 48V",       "Power",              1, 16, 5,  2, 1200, "CATL"),
    ("BAT-002", "BMS Controller Board",          "Power",              1, 8,  10, 5,  380, "Texas Instruments"),
    ("PCB-001", "Main CPU Board",                "PCBAs",              1, 12, 5,  2, 2200, "Foxconn"),
    ("PCB-002", "Motor Controller PCB",          "PCBAs",              6, 10, 20, 10, 340, "Jabil"),
    ("PCB-003", "Sensor Fusion Board",           "PCBAs",              1, 10, 8,  5,  580, "Jabil"),
    ("PCB-004", "Power Distribution Board",      "PCBAs",              1, 8,  10, 5,  420, "Foxconn"),
    ("SEN-001", "LiDAR Unit",                    "Sensors",            1, 20, 3,  1, 3400, "Velodyne"),
    ("SEN-002", "RGB-D Camera",                  "Sensors",            2, 14, 6,  2,  890, "Intel RealSense"),
    ("SEN-003", "IMU Module",                    "Sensors",            2, 6,  20, 10, 180, "Bosch Sensortec"),
    ("SEN-004", "Force-Torque Sensor",           "Sensors",            4, 12, 8,  4,  620, "ATI Industrial"),
    ("STR-001", "Carbon Fiber Torso Shell",      "Structural",         1, 10, 4,  2,  980, "Toray Composites"),
    ("STR-002", "Aluminum Arm Link - Upper",     "Structural",         2, 6,  10, 5,  240, "Precision Parts Inc"),
    ("STR-003", "Aluminum Arm Link - Lower",     "Structural",         2, 6,  10, 5,  240, "Precision Parts Inc"),
    ("STR-004", "Titanium Hip Bracket",          "Structural",         1, 8,  6,  3,  680, "Titanium Arts"),
    ("STR-005", "Aluminum Leg Link - Upper",     "Structural",         2, 6,  10, 5,  260, "Precision Parts Inc"),
    ("STR-006", "Aluminum Leg Link - Lower",     "Structural",         2, 6,  10, 5,  260, "Precision Parts Inc"),
    ("STR-007", "Foot Assembly (molded)",        "Structural",         2, 8,  8,  4,  320, "Nypro"),
    ("CAB-001", "High-Flex Motor Cable Harness", "Cables & Connectors",1, 6,  15, 5,  180, "Molex"),
    ("CAB-002", "Sensor Cable Assembly",         "Cables & Connectors",1, 6,  15, 5,  120, "Molex"),
    ("HW-001",  "Precision Fastener Kit",        "Hardware",           1, 4,  30, 10,  85, "Bossard"),
    ("HW-002",  "Bearing Set - Joints",          "Hardware",           12, 6, 50, 20, 42,  "SKF"),
    ("HW-003",  "Harmonic Drive Gearbox",        "Hardware",           6, 18, 4,  2, 1100, "Harmonic Drive LLC"),
    ("MISC-001","Thermal Interface Material",    "Miscellaneous",      1, 4,  20, 10,  35, "Bergquist"),
]

BOM_COLS = ["part_number","description","category","qty_per_unit",
            "lead_time_wks","safety_stock","lot_size","unit_cost","supplier"]


def get_bom() -> pd.DataFrame:
    return pd.DataFrame(BOM_DATA, columns=BOM_COLS)


# ── On-Hand Inventory ─────────────────────────────────────────────────────────
INVENTORY_DATA = {
    "MOT-001": 35, "MOT-002": 18, "MOT-003": 8,  "MOT-004": 25, "MOT-005": 12,
    "ACT-001": 5,  "ACT-002": 14, "BAT-001": 3,  "BAT-002": 22, "PCB-001": 4,
    "PCB-002": 60, "PCB-003": 9,  "PCB-004": 18, "SEN-001": 2,  "SEN-002": 10,
    "SEN-003": 55, "SEN-004": 12, "STR-001": 7,  "STR-002": 20, "STR-003": 20,
    "STR-004": 8,  "STR-005": 18, "STR-006": 18, "STR-007": 10, "CAB-001": 30,
    "CAB-002": 25, "HW-001":  45, "HW-002": 90,  "HW-003": 6,   "MISC-001": 60,
}

def get_inventory() -> pd.DataFrame:
    return pd.DataFrame(
        [(k, v) for k, v in INVENTORY_DATA.items()],
        columns=["part_number", "on_hand"]
    )


# ── Production Schedule (12 weeks) ───────────────────────────────────────────
def get_production_schedule(start_week: int = 1, units_override: list = None) -> pd.DataFrame:
    # Ramp: 2 → 3 → 4 → 5 → 6 → 8 → 8 → 10 → 10 → 12 → 12 → 15
    default_units = [2, 3, 4, 5, 6, 8, 8, 10, 10, 12, 12, 15]
    units = units_override if units_override else default_units
    weeks = [f"Wk {start_week + i}" for i in range(len(units))]
    return pd.DataFrame({"week": weeks, "units_planned": units})


# ── Supplier OTD (trailing 8 weeks) ──────────────────────────────────────────
OTD_DATA = {
    "Maxon Motor AG":      [100,100,95,100,90,100,95,88],
    "Faulhaber GmbH":      [100,100,100,95,100,100,90,95],
    "Thomson Industries":  [90, 85, 90, 80, 90, 85, 80, 75],
    "CATL":                [100,100,90,100,95,100,100,90],
    "Texas Instruments":   [100,100,100,100,100,95,100,100],
    "Foxconn":             [95, 90, 95, 90, 85, 90, 88, 92],
    "Jabil":               [100,95,100,95,100,90,95,100],
    "Velodyne":            [80, 75, 80, 70, 65, 80, 75, 70],
    "Intel RealSense":     [90, 90, 85, 90, 88, 85, 90, 88],
    "Bosch Sensortec":     [100,100,100,100,100,100,100,100],
    "ATI Industrial":      [95, 90, 95, 90, 95, 90, 85, 90],
    "Toray Composites":    [100,95,100,100,95,100,100,95],
    "Precision Parts Inc": [100,100,95,100,100,95,100,100],
    "Titanium Arts":       [90, 85, 90, 88, 85, 90, 88, 85],
    "Nypro":               [100,100,100,95,100,100,95,100],
    "Molex":               [100,100,100,100,100,100,100,100],
    "Bossard":             [100,100,100,100,100,100,100,100],
    "SKF":                 [100,100,100,100,100,95,100,100],
    "Harmonic Drive LLC":  [75, 70, 80, 70, 75, 65, 70, 68],
    "Bergquist":           [100,100,100,100,100,100,100,100],
}

def get_supplier_otd() -> pd.DataFrame:
    rows = []
    weeks = [f"Wk {i}" for i in range(-7, 1)]
    for supplier, otds in OTD_DATA.items():
        for w, o in zip(weeks, otds):
            rows.append({"supplier": supplier, "week": w, "otd_pct": o})
    return pd.DataFrame(rows)
