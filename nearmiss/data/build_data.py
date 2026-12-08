import json
from pathlib import Path

HERE = Path(__file__).parent

SITE = {
    "company": "Norvale Industries",
    "site": "Eastport Plant",
    "description": "Fictional mid-size chemical processing plant, three shifts, about 240 workers.",
    "safety_manager": "Maria Okafor",
    "operations_manager": "Daniel Reyes",
    "areas": {
        "U100": {"name": "Unit 100 Feed and Pump House", "supervisor": "Unit 100 shift supervisor"},
        "U200": {"name": "Unit 200 Reaction", "supervisor": "Unit 200 shift supervisor"},
        "U300": {"name": "Unit 300 Separation", "supervisor": "Unit 300 shift supervisor"},
        "TF": {"name": "Tank Farm", "supervisor": "Tank farm shift supervisor"},
        "LB": {"name": "Loading Bay", "supervisor": "Loading bay supervisor"},
        "UT": {"name": "Utilities", "supervisor": "Utilities shift supervisor"},
        "WH": {"name": "Warehouse", "supervisor": "Warehouse supervisor"},
        "WS": {"name": "Maintenance Workshop", "supervisor": "Workshop supervisor"},
        "CB": {"name": "Control Building", "supervisor": "Control room shift lead"},
        "YD": {"name": "Yard and Gates", "supervisor": "Site services supervisor"},
    },
}

# criticality: A = safety-critical (major accident hazard), B = important, C = general
ASSETS = [
    ("P-101", "Condensate transfer pump A", "pump", "U100", "A",
     ["pump 101", "p101", "condensate pump a", "transfer pump a", "pump a", "psv-104", "psv 104",
      "relief valve on pump a", "safety valve on pump a"]),
    ("P-102", "Condensate transfer pump B", "pump", "U100", "A",
     ["pump 102", "p102", "condensate pump b", "transfer pump b", "pump b", "psv-105", "psv 105"]),
    ("F-110", "Feed filter skid", "filter", "U100", "B", ["feed filter", "filter skid", "f110", "strainer skid"]),
    ("V-120", "Feed surge drum", "vessel", "U100", "A", ["surge drum", "feed drum", "v120"]),
    ("E-130", "Feed preheater", "heat exchanger", "U100", "B", ["preheater", "feed heater", "e130", "exchanger 130"]),
    ("R-201", "Reactor 1", "reactor", "U200", "A", ["reactor 1", "reactor one", "r201", "reactor 1 agitator"]),
    ("R-202", "Reactor 2", "reactor", "U200", "A", ["reactor 2", "reactor two", "r202", "reactor 2 agitator"]),
    ("K-210", "Recycle gas compressor", "compressor", "U200", "A",
     ["recycle compressor", "recycle gas compressor", "gas compressor", "k210"]),
    ("V-220", "Reactor knock-out drum", "vessel", "U200", "B", ["knock-out drum", "knockout drum", "ko drum", "v220"]),
    ("CS-230", "Catalyst loading station", "station", "U200", "B",
     ["catalyst hopper", "catalyst loading", "catalyst station", "cs230"]),
    ("C-301", "Distillation column 1", "column", "U300", "A",
     ["column 301", "distillation column", "splitter column", "tower 301", "c301", "column 1"]),
    ("C-302", "Stripper column", "column", "U300", "A", ["stripper", "column 302", "c302", "stripper tower"]),
    ("E-310", "Reboiler", "heat exchanger", "U300", "B", ["reboiler", "e310"]),
    ("V-320", "Reflux drum", "vessel", "U300", "B", ["reflux drum", "v320"]),
    ("P-330", "Reflux pump", "pump", "U300", "B", ["reflux pump", "p330", "pump 330"]),
    ("FL-340", "Flare knock-out drum and flare line", "flare", "U300", "A",
     ["flare", "flare line", "flare header", "flare drum", "fl340"]),
    ("T-401", "Storage tank 1 (gasoline blend)", "tank", "TF", "A",
     ["tank 401", "tank 1", "gasoline tank", "t401", "lt-401", "lt 401", "level gauge on tank 401"]),
    ("T-402", "Storage tank 2 (solvent)", "tank", "TF", "A", ["tank 402", "tank 2", "solvent tank", "t402"]),
    ("T-403", "Storage tank 3 (caustic)", "tank", "TF", "B", ["tank 403", "tank 3", "caustic tank", "t403"]),
    ("T-404", "Slop tank", "tank", "TF", "B", ["slop tank", "tank 404", "t404"]),
    ("BW-410", "Tank farm bund wall and drains", "bund", "TF", "B",
     ["bund", "bund wall", "dike", "tank farm drain", "bund drain"]),
    ("LA-501", "Truck loading arm 1", "loading arm", "LB", "A", ["loading arm 1", "arm 1", "bay 1 loading arm", "la501"]),
    ("LA-502", "Truck loading arm 2", "loading arm", "LB", "A", ["loading arm 2", "arm 2", "bay 2 loading arm", "la502"]),
    ("LB-520", "Loading gantry platform and stairs", "structure", "LB", "C",
     ["loading gantry", "gantry stairs", "loading platform", "gantry platform"]),
    ("RD-530", "Loading bay pedestrian crossing", "road", "LB", "B",
     ["pedestrian crossing", "loading bay crossing", "crossing at the loading bay", "zebra crossing", "crossing"]),
    ("B-601", "Steam boiler 1", "boiler", "UT", "A", ["boiler 1", "boiler one", "b601"]),
    ("B-602", "Steam boiler 2", "boiler", "UT", "A", ["boiler 2", "boiler two", "b602"]),
    ("AC-610", "Instrument air compressor", "compressor", "UT", "B",
     ["instrument air compressor", "instrument air", "air compressor", "ac610"]),
    ("CT-620", "Cooling tower", "cooling tower", "UT", "C", ["cooling tower", "ct620"]),
    ("SS-630", "Main electrical substation", "electrical", "UT", "A",
     ["substation", "switch room", "mcc room", "switchgear", "ss630"]),
    ("FW-640", "Firewater pump house", "fire protection", "UT", "A",
     ["fire pumps", "fire pump", "firewater pump", "firewater pumps", "fire water pump house", "fw640"]),
    ("WH-701", "Chemical warehouse racking", "racking", "WH", "B",
     ["warehouse racks", "warehouse racking", "racking", "pallet racks", "shelving"]),
    ("FT-710", "Warehouse forklift fleet", "vehicle", "WH", "B", ["warehouse forklift", "forklift charging bay"]),
    ("CR-801", "Workshop overhead crane", "crane", "WS", "B",
     ["overhead crane", "workshop crane", "gantry crane", "workshop hoist", "cr801"]),
    ("WB-810", "Welding and grinding bay", "workshop bay", "WS", "B", ["welding bay", "grinding bay", "bench grinder"]),
    ("DCS-901", "Control room alarm and control system", "control system", "CB", "A",
     ["control room alarms", "dcs", "alarm panel", "control system", "alarm system", "control room"]),
    ("GT-950", "Main gate and site road", "road", "YD", "C", ["main gate", "site road", "gate house", "car park"]),
]

HAZARDS = {
    "gas_release": {"label": "Gas or vapour release", "family": "process", "potential": 4,
                    "definition": "Smell, leak or detector alarm of flammable or toxic gas or vapour."},
    "liquid_leak_spill": {"label": "Liquid leak or spill", "family": "process", "potential": 3,
                          "definition": "Process liquid, oil, fuel or chemical leaking, dripping or spilled."},
    "pressure_overfill": {"label": "Overpressure or overfill", "family": "process", "potential": 4,
                          "definition": "Pressure too high, vessel or tank close to overfilling, relief device lifting or missing."},
    "fire_ignition": {"label": "Fire or ignition source", "family": "process", "potential": 4,
                      "definition": "Smoke, flame, sparks, hot work or hot surface near flammables."},
    "isolation_lockout": {"label": "Isolation or lock-out failure", "family": "process", "potential": 4,
                          "definition": "Equipment not isolated, lock or tag missing, wrong valve line-up, work on live equipment."},
    "alarm_instrument": {"label": "Alarm or instrument fault", "family": "process", "potential": 3,
                         "definition": "Gauge, transmitter, alarm or trip stuck, wrong, inhibited or untested, with no leak yet."},
    "confined_space": {"label": "Confined space", "family": "process", "potential": 4,
                       "definition": "Entry into a vessel, tank, pit or drain without proper permit, gas test or standby."},
    "hazardous_storage": {"label": "Dangerous goods stored unsafely", "family": "process", "potential": 4,
                          "definition": "Explosive, flammable or reactive material stored in an unsuitable place or condition."},
    "structural_integrity": {"label": "Structural damage", "family": "structure", "potential": 4,
                             "definition": "Cracks, corrosion or damage to a load-bearing structure, support or foundation."},
    "crowd_density": {"label": "Dangerous crowding", "family": "public", "potential": 4,
                      "definition": "Too many people in a confined place, people being pushed or unable to move."},
    "work_at_height": {"label": "Work at height", "family": "personal", "potential": 3,
                       "definition": "Scaffold, ladder, roof or platform defect, missing edge protection, falling-object risk."},
    "lifting_dropped_object": {"label": "Lifting or dropped object", "family": "personal", "potential": 3,
                               "definition": "Crane, hoist, sling or load problem; a load dropped or swinging over people."},
    "vehicle_traffic": {"label": "Vehicle and pedestrian traffic", "family": "personal", "potential": 3,
                        "definition": "Forklift, truck or car close call with a person, speeding, blind spot, reversing."},
    "electrical": {"label": "Electrical", "family": "personal", "potential": 3,
                   "definition": "Exposed live parts, damaged cable, open panel, shock or arc risk."},
    "ppe_behaviour": {"label": "PPE or unsafe behaviour", "family": "personal", "potential": 2,
                      "definition": "Missing or wrong protective equipment, short-cut or rule not followed, no equipment defect."},
    "slip_trip_housekeeping": {"label": "Slip, trip or housekeeping", "family": "personal", "potential": 1,
                               "definition": "Wet floor, trip hazard, poor lighting, clutter, blocked walkway."},
}


# Only the warnings the demo needs stay open; everything else in the history was dealt with.
STILL_OPEN = {"NM-0862", "NM-0897", "NM-0871"}


def seed():
    # (id, days_ago, shift, asset, hazard, flags, status, closed_days_ago, closure, reporter, text)
    # flags: s = safeguard bypassed, h = handover gap, d = immediate danger
    rows = [
        # --- hidden pattern A: P-101 gas smell (demo case) ---
        ("NM-0862", 38, "evening", "P-101", "gas_release", "", "open", None, None, "Field operator",
         "Faint gas smell at the seal end of condensate pump A during rounds. Portable detector read 4% LEL and then cleared. Asked maintenance to look at the seal."),
        ("NM-0897", 12, "day", "P-101", "gas_release", "", "open", None, None, "Maintenance technician",
         "Gas smell again near P-101. Fixed detector alarmed for about a minute. Seal area looks wet. Job is on the maintenance list but not scheduled."),
        # --- hidden pattern B: T-401 level gauge sticking ---
        ("NM-0841", 60, "night", "T-401", "alarm_instrument", "", "closed", 55, "fixed", "Tank farm operator",
         "Level gauge on tank 401 stopped moving for about 20 minutes while filling. Came back after the transmitter was tapped."),
        ("NM-0871", 31, "day", "T-401", "alarm_instrument", "", "open", None, None, "Tank farm operator",
         "Tank 401 level reading froze again during a transfer. Had to dip the tank by hand to know the level."),
        # --- hidden pattern C: loading bay crossing ---
        ("NM-0855", 44, "day", "RD-530", "vehicle_traffic", "", "closed", 40, "fixed", "Loading bay operator",
         "Forklift crossed the pedestrian crossing at the loading bay without stopping. Drivers were briefed at the toolbox talk."),
        ("NM-0889", 17, "evening", "RD-530", "vehicle_traffic", "", "open", None, None, "Contractor",
         "Forklift reversed over the loading bay crossing with no banksman. I had to jump back. The corner mirror is broken."),
        # --- hidden pattern D: C-301 scaffold ---
        ("NM-0879", 25, "day", "C-301", "work_at_height", "", "open", None, None, "Scaffolder",
         "Scaffold on the east side of column 301 has two loose boards on the third lift and no toe board."),
        ("NM-0893", 15, "night", "C-301", "work_at_height", "", "open", None, None, "Field operator",
         "Scaffold tag at C-301 is out of date and the third-level handrail moves when you lean on it."),
        # --- hidden pattern E: K-210 vibration trip inhibited ---
        ("NM-0884", 20, "night", "K-210", "alarm_instrument", "s", "open", None, None, "Control room operator",
         "High vibration trip on the recycle compressor K-210 has been inhibited to stop nuisance trips. No bypass form in the log."),
        # --- routine history ---
        ("NM-0823", 88, "day", "LB-520", "slip_trip_housekeeping", "", "closed", 86, "fixed", "Truck driver",
         "Oil patch on the loading gantry stairs. Cleaned up."),
        ("NM-0826", 85, "night", "CT-620", "slip_trip_housekeeping", "", "closed", 80, "fixed", "Field operator",
         "Two lights out on the cooling tower walkway."),
        ("NM-0829", 83, "day", "WH-701", "lifting_dropped_object", "", "closed", 79, "fixed", "Warehouse operator",
         "Pallet of drums sitting half off the beam on rack row C. Repositioned."),
        ("NM-0832", 80, "evening", "B-601", "liquid_leak_spill", "", "closed", 74, "fixed", "Utilities operator",
         "Small steam condensate leak at boiler 1 blowdown valve gland."),
        ("NM-0835", 77, "day", "WB-810", "ppe_behaviour", "", "closed", 77, "no_action", "Workshop supervisor",
         "Apprentice grinding without a face shield. Stopped and coached."),
        ("NM-0838", 73, "day", "GT-950", "vehicle_traffic", "", "closed", 70, "fixed", "Security officer",
         "Delivery van speeding on the site road by the main gate. Driver warned and speed sign replaced."),
        ("NM-0843", 68, "night", "E-130", "liquid_leak_spill", "", "closed", 61, "fixed", "Field operator",
         "Drip from the feed preheater channel head flange. Bolts re-torqued."),
        ("NM-0848", 63, "evening", "SS-630", "electrical", "", "closed", 58, "fixed", "Electrician",
         "Substation door left unlocked after contractor visit."),
        ("NM-0851", 59, "day", "V-320", "liquid_leak_spill", "", "closed", 52, "fixed", "Field operator",
         "Weep from the reflux drum level bridle drain plug."),
        ("NM-0853", 57, "night", "AREA-U200", "slip_trip_housekeeping", "", "closed", 55, "fixed", "Field operator",
         "Hose left across the walkway in Unit 200."),
        ("NM-0857", 52, "day", "T-403", "liquid_leak_spill", "", "closed", 45, "fixed", "Tank farm operator",
         "White crust on the caustic tank outlet flange, slow seep. Gasket changed."),
        ("NM-0859", 49, "evening", "FT-710", "vehicle_traffic", "", "closed", 47, "fixed", "Warehouse operator",
         "Warehouse forklift horn not working. Taken out of service and repaired."),
        ("NM-0860", 47, "day", "CS-230", "ppe_behaviour", "", "closed", 47, "no_action", "Process technician",
         "Contractor at the catalyst loading station without a dust mask. Corrected on the spot."),
        ("NM-0864", 42, "night", "AC-610", "alarm_instrument", "", "closed", 36, "fixed", "Utilities operator",
         "Instrument air compressor low pressure alarm came in late. Switch recalibrated."),
        ("NM-0866", 40, "day", "LA-502", "liquid_leak_spill", "", "closed", 35, "fixed", "Loading bay operator",
         "Drip from loading arm 2 swivel joint after a truck load. Seal changed."),
        ("NM-0868", 36, "evening", "AREA-WS", "slip_trip_housekeeping", "", "closed", 34, "fixed", "Fitter",
         "Swarf and offcuts on the workshop floor by the lathes."),
        ("NM-0869", 35, "day", "R-202", "isolation_lockout", "", "closed", 33, "fixed", "Process technician",
         "Lock missing from the reactor 2 agitator isolator during cleaning. Work stopped and lock fitted before anyone entered."),
        ("NM-0873", 30, "night", "BW-410", "liquid_leak_spill", "", "closed", 22, "fixed", "Tank farm operator",
         "Rainwater drain valve in the tank farm bund found open. Closed and tagged."),
        ("NM-0875", 28, "day", "B-602", "alarm_instrument", "", "closed", 21, "fixed", "Utilities operator",
         "Boiler 2 low water alarm did not sound during the weekly test. Probe cleaned and retested."),
        ("NM-0877", 26, "evening", "E-310", "fire_ignition", "", "closed", 24, "fixed", "Field operator",
         "Insulation on the reboiler steam line smouldering where oil had soaked in. Removed and replaced."),
        ("NM-0881", 23, "day", "WH-701", "slip_trip_housekeeping", "", "open", None, None, "Warehouse operator",
         "Shrink wrap and broken pallet wood left in aisle 3 of the warehouse racking."),
        ("NM-0883", 21, "day", "V-220", "liquid_leak_spill", "", "open", None, None, "Process technician",
         "Slight oily weep at the knock-out drum drain valve."),
        ("NM-0886", 19, "evening", "GT-950", "slip_trip_housekeeping", "", "open", None, None, "Security officer",
         "Pothole on the site road just inside the main gate."),
        ("NM-0888", 18, "day", "P-330", "liquid_leak_spill", "", "closed", 12, "fixed", "Field operator",
         "Reflux pump seal dripping about one drop a second. Seal flush adjusted."),
        ("NM-0891", 16, "night", "DCS-901", "alarm_instrument", "", "open", None, None, "Control room operator",
         "About 40 standing alarms on the control room panel overnight, most of them known nuisance alarms."),
        ("NM-0895", 14, "day", "LA-501", "ppe_behaviour", "", "closed", 14, "no_action", "Loading bay supervisor",
         "Truck driver on loading arm 1 without safety glasses. Reminded."),
        ("NM-0899", 11, "evening", "F-110", "liquid_leak_spill", "", "open", None, None, "Field operator",
         "Feed filter skid drain cap missing, small puddle under the skid."),
        ("NM-0900", 10, "day", "CR-801", "lifting_dropped_object", "", "open", None, None, "Fitter",
         "Sling with a cut cover found on the workshop crane rack. Tagged out."),
        ("NM-0904", 8, "night", "AREA-U300", "slip_trip_housekeeping", "", "open", None, None, "Field operator",
         "Grating panel loose on the Unit 300 pipe rack walkway."),
        ("NM-0905", 7, "day", "T-404", "liquid_leak_spill", "", "open", None, None, "Tank farm operator",
         "Slop tank sample point dripping after sampling."),
        ("NM-0906", 6, "evening", "FW-640", "alarm_instrument", "", "open", None, None, "Utilities operator",
         "Firewater pump weekly start test took three attempts before the diesel pump ran."),
        ("NM-0907", 5, "day", "WB-810", "fire_ignition", "", "closed", 4, "fixed", "Welder",
         "Welding screen in the welding bay scorched and a rag caught light. Put out with the extinguisher at once."),
        ("NM-0908", 4, "night", "AREA-TF", "slip_trip_housekeeping", "", "open", None, None, "Tank farm operator",
         "Poor lighting on the tank farm stairs between tanks 2 and 3."),
        ("NM-0909", 3, "day", "R-201", "ppe_behaviour", "", "closed", 3, "no_action", "Process technician",
         "Sampling at reactor 1 done without the long gloves. Operator reminded of the sampling procedure."),
        ("NM-0910", 2, "evening", "AREA-LB", "slip_trip_housekeeping", "", "open", None, None, "Loading bay operator",
         "Hoses and drip trays left across the loading bay walkway."),
    ]
    out = []
    for rid, days, shift, asset, hazard, flags, status, closed, closure, reporter, text in rows:
        if status == "open" and rid not in STILL_OPEN:
            status, closed, closure = "closed", max(days - 3, 1), "fixed"
        out.append({
            "id": rid, "days_ago": days, "shift": shift, "asset_id": asset, "hazard_type": hazard,
            "safeguard_bypassed": "s" in flags, "handover_gap": "h" in flags, "immediate_danger": "d" in flags,
            "status": status, "closed_days_ago": closed, "closure": closure, "reporter": reporter, "text": text,
            "source": "imported from the old near-miss spreadsheet",
        })
    return out


AREA_ALIASES = {
    "U100": ["unit 100", "pump house", "feed area"],
    "U200": ["unit 200", "reaction area", "reactor area"],
    "U300": ["unit 300", "separation area", "pipe rack"],
    "TF": ["tank farm"],
    "LB": ["loading bay", "truck bay"],
    "UT": ["utilities", "boiler house", "utilities area"],
    "WH": ["warehouse"],
    "WS": ["workshop", "maintenance workshop"],
    "CB": ["control building"],
    "YD": ["yard", "contractor compound"],
}

SEED_DECISIONS = [
    {"id": "D-0031", "days_ago": 55, "report_id": "NM-0841", "asset_id": "T-401", "decision": "CLOSE",
     "verdict_at_decision": "WATCH", "decided_by": "Instrument supervisor",
     "note": "Level transmitter freed and recalibrated. Returned to service. No root cause found."},
    {"id": "D-0038", "days_ago": 40, "report_id": "NM-0855", "asset_id": "RD-530", "decision": "CLOSE",
     "verdict_at_decision": "WATCH", "decided_by": "Loading bay supervisor",
     "note": "Drivers briefed at the toolbox talk. No physical change made to the crossing."},
    {"id": "D-0044", "days_ago": 33, "report_id": "NM-0869", "asset_id": "R-202", "decision": "CLOSE",
     "verdict_at_decision": "WATCH", "decided_by": "Safety Manager (Maria Okafor)",
     "note": "Work stopped until a personal lock was fitted. Standing instruction: no work on any equipment without a personal lock, no exceptions."},
]


def assets():
    out = []
    for aid, name, kind, area, crit, aliases in ASSETS:
        out.append({"id": aid, "name": name, "type": kind, "area": area, "criticality": crit, "aliases": aliases})
    for code, area in SITE["areas"].items():
        out.append({"id": f"AREA-{code}", "name": f"{area['name']} (general area)", "type": "area", "area": code,
                    "criticality": "C", "aliases": [area["name"].lower()] + AREA_ALIASES[code]})
    return out


def main():
    (HERE / "site.json").write_text(json.dumps(SITE, indent=2))
    (HERE / "assets.json").write_text(json.dumps(assets(), indent=2))
    (HERE / "hazards.json").write_text(json.dumps(HAZARDS, indent=2))
    (HERE / "seed_reports.json").write_text(json.dumps(seed(), indent=2))
    (HERE / "seed_decisions.json").write_text(json.dumps(SEED_DECISIONS, indent=2))
    print(f"assets={len(assets())} hazards={len(HAZARDS)} seed_reports={len(seed())} seed_decisions={len(SEED_DECISIONS)}")


if __name__ == "__main__":
    main()
