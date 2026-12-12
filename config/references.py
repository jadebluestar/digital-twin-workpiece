"""
config/references.py
====================

Reference list (Version 4).  Single source for the References expander in the
GUI and the References section of README.md.

status values
-------------
"Verified"      the page was found and shows the value(s) listed in `supports`
"Partly verified" the page was found; some of the listed values could not be
                confirmed there (stated in `supports`)
"Not verified"  no matching page could be identified
"Project document" supplied project material (not available online)
"""
from __future__ import annotations

REFERENCES: list[dict] = [
    dict(id="PROJECT_PDF", organisation="Project Group B31, KLSGIT Belagavi",
         title="Chatter in Slender Tools: Project Progress in Simple Words (project report)",
         url="",
         supports="ANSYS natural frequencies, damping-ratio table, process damping, "
                  "stability limits and validation targets (config/parameters.py)",
         status="Project document"),
    dict(id="BENCHMARK_PAPER", organisation="Gopalakrishna H D, Shraddha A, G. V. Kulkarni (RVCE)",
         title="Enhancing Chatter Resistance in Deep Hole Boring ... Length-to-Diameter (L/D) "
               "Ratio, Table I Material Properties",
         url="",
         supports="Tool-bar material density and Young's modulus (AISI 4340, tungsten carbide, "
                  "aluminium); benchmark cut 1000 rpm, 0.8 mm, 0.2 mm/rev",
         status="Project document"),
    dict(id="SANDVIK_TOOL_SETUP", organisation="Sandvik Coromant",
         title="Turning tool set-up",
         url="https://sandvik.coromant.com/en-us/knowledge/general-turning/tool-set-up",
         supports="Maximum overhang: steel bars 4 × BD, carbide bars 6 × BD (turning); "
                  "steel dampened bars 7–10 × BD",
         status="Verified"),
    dict(id="SANDVIK_TURNING_SILENT", organisation="Sandvik Coromant",
         title="Silent Tools turning application guide",
         url="https://www.sandvik.coromant.com/en-gb/turning-appl-guide",
         supports="Steel dampened bars up to 10 × BD; carbide-reinforced dampened bars 14 × BD",
         status="Verified"),
    dict(id="SANDVIK_BORING", organisation="Sandvik Coromant",
         title="How to apply boring",
         url="https://www.sandvik.coromant.com/en-gb/knowledge/boring/how-to-apply-boring",
         supports="Starting speeds for fine boring: 120 m/min short steel and carbide bars with "
                  "inserts; 90 m/min long steel bars; 60 m/min solid carbide bars with ground "
                  "geometry",
         status="Verified"),
    dict(id="SANDVIK_LONG_OVERHANGS", organisation="Sandvik Coromant",
         title="Machining with long overhangs – Considerations",
         url="https://sandvik.coromant.com/en-us/knowledge/machine-tooling-solutions/"
             "tooling-considerations/long-overhangs",
         supports="Vibration tendency above about 4 × D; damped bars for longer overhangs",
         status="Verified"),
    dict(id="KENNAMETAL_DEFLECTION", organisation="Kennametal",
         title="Boring bar deflection (engineering calculator)",
         url="https://www.kennametal.com/en/resources/engineering-calculators/"
             "turning-calculators/boring-bar-deflection.html",
         supports="Heavy-metal (tungsten alloy) modulus 48 × 10^6 psi = 330.9 GPa, used in the "
                  "material database. Steel 30 × 10^6 psi listed there; the application uses "
                  "the base paper's 209 GPa for steel and 555 GPa for carbide",
         status="Partly verified"),
    dict(id="HAAS_BARS", organisation="Haas Automation",
         title="Carbide vs Steel Boring Bars (tooling information sheet, PDF)",
         url="https://www.haascnc.com/content/dam/haascnc/ecommerce-assets/linedrawings/"
             "lathe_tooling/id_toolholding/Carbide%20vs%20Steel%20Boring%20Bars.pdf",
         supports="Overhang: carbide bars up to 5 × shank diameter, steel bars 3 × (more "
                  "conservative than the Sandvik values used in the application)",
         status="Partly verified"),
    dict(id="MITSUBISHI_PCLN", organisation="Mitsubishi Materials",
         title="Boring bar PCLN – recommended cutting conditions (PDF)",
         url="https://www.mitsubishicarbide.net/contents/mht/enuk/manual/boring_PCLN.pdf",
         supports="Coated carbide, carbon/alloy steel 180–350 HB, bars L/D < 3: 80–140 m/min, "
                  "feed 0.1–0.4 mm/rev, depth up to 5.0 mm. The 105–190 m/min low-carbon "
                  "steel range was not found",
         status="Partly verified"),
    dict(id="MITSUBISHI_CBN", organisation="Mitsubishi Materials",
         title="CBN / PCD inserts – non-coated grades",
         url="https://www.mmc-carbide.com/us/technical_information/tec_turning_tools/"
             "tec_cbn_pcd_insert/grades/tec_cbn_pcd_non_coated",
         supports="CBN grades for hardened steel. The 170 m/min, 0.05–0.3 mm/rev and "
                  "0.05–0.3 mm values were not found",
         status="Partly verified"),
    dict(id="NTK_JX1", organisation="NTK Cutting Tools",
         title="Roughing to semi-finishing of heat resistant alloys | BIDEMICS (JX1, JX3)",
         url="https://www.ntkcuttingtools.com/uk/products/hrsa/jx1jx3/index.html",
         supports="JX1 for heat-resistant alloys: 180–480 m/min, depth 1.0–2.5 mm "
                  "(this page lists feed 0.12–0.27 mm/rev)",
         status="Verified"),
    dict(id="NTK_BIDEMICS_PDF", organisation="NTK Cutting Tools",
         title="BIDEMICS catalogue (PDF)",
         url="https://ntkcuttingtools.com/us/media/download/image/pdf/BIDEMICS_ver3.pdf",
         supports="JX1 roughing: 180–480 m/min, feed 0.15–0.30 mm/rev, depth 1.0–2.5 mm",
         status="Verified"),
    dict(id="BIG_DAISHOWA_CUTTING_DATA", organisation="BIG DAISHOWA",
         title="Boring Tools Cutting Data Tables",
         url="https://catalog.bigdaishowa.com/view/853396",
         supports="PCD on aluminium: maximum cutting speed usually limited by spindle speed, "
                  "tool length or chip control rather than by the tool material",
         status="Verified"),
    dict(id="CTEMAG", organisation="C.T.E.M.A.G. (as named in the supplied material)",
         title="Not identified. Possibly Cutting Tool Engineering magazine (ctemag.com)",
         url="",
         supports="Supplied as a source for bar-material guidance (heavy-metal overhang about "
                  "6:1). No matching page could be identified",
         status="Not verified"),
]

