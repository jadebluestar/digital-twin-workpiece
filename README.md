# Chatter Digital Twin (final material update)

*Digital-twin-based mathematical modelling and numerical analysis of tool-workpiece
interface-induced chatter in slender tools for end milling and deep-hole boring*
(Group B31, KLSGIT Belagavi; guide: Prof. Gourav Vivek Kulkarni)

The application solves the project's regenerative chatter model:

```
m x'' + c x' + (k + Λ) x − Λ x(t − T) = 0
```

and shows the result as a stability lobe diagram (SLD), a displacement-time
response and a frequency spectrum (virtual accelerometer).

## What changed in the final material update

- **Corrected tool-bar material database** (`config/materials.py`, the only place material properties are defined). Each material stores name, Young's modulus, density, Poisson's ratio, damping configuration, description and a source for every property:

  | Tool-bar material | E [GPa] | Density [kg/m³] | Poisson's ratio | Source |
  |---|---:|---:|---:|---|
  | AISI 4340 Steel | 209 | 7850 | 0.30 | Base paper, Table I |
  | Steel, Damped | 209 | 7850 | 0.30 | Same steel body as AISI 4340 |
  | Solid Carbide (Tungsten Carbide) | 555 | 15800 | 0.28 | Base paper, Table I |
  | Heavy Metal (Tungsten Alloy) | 330.9 | 17000 | 0.28 | Kennametal for E; alloy data sheet for density; Poisson's ratio approximate |
  | Carbide-Reinforced, Damped | – | – | – | Steel body with carbide core: properties depend on the actual bar and must be specified before analysis |
  | Aluminium | 70 | 2710 | 0.33 | Base paper, Table I (kept from earlier versions) |

  The earlier generic 620 GPa carbide modulus and the separate "Steel" entry without a density are gone. Tungsten carbide (bar) and tungsten heavy alloy are separate materials.
- **All four supplied bars run the full analysis.** Only Carbide-Reinforced, Damped is not analysed; selecting it shows one short line and disables Run Analysis. Nothing is substituted from steel or carbide.
- **Damping kept separate.** Every bar uses the project's existing damping configuration (modified / damped bar ζ table), still editable in Advanced Model Settings. No material-specific damping ratios were invented.
- **Insert materials carry no structural properties.** Coated Carbide data updated for boring steel (80–140 m/min, 0.1–0.4 mm/rev, 0.1–5 mm; starting point 100–120 m/min, 0.2 mm/rev, 0.5–2 mm). The insert does not change any result.
- **Cleaner dashboard.** No properties, recommendations or explanations under the dropdowns. A short line appears only when L/D exceeds the bar's overhang guideline. Reference data, the operating-point check against the insert, material table and sources are in the expanders below the graphs; notes on a result are in a collapsed "Notes on this result" box.
- **Results recalculate when the bar material changes** (after the first Run Analysis), so the SLD and graphs never show the previously selected material.
- **Results unchanged** for AISI 4340, Aluminium and solid carbide: 36 input combinations give values identical to Version 5.

## What changed in Version 5 (superseded by the final update)

- Tungsten Carbide was moved from the tool-bar dropdown to the insert dropdown, and the reference-table bars were added to the tool-bar dropdown without densities. The final update replaces this with the supplied material data above.

## What changed in Version 4

- **No Solid / Modified selector.** The tool type is no longer shown. Internally the application still uses it to choose the damping-ratio data set, and it is fixed to the project's modified (damped) boring bar, the Version 3 default (`config/parameters.py`, `INTERNAL_TOOL_TYPE`). The SLD shows the selected tool only; curve labels no longer contain the tool type. The engine still accepts the solid bar, so the project's published solid-bar results stay reproducible in the tests and the validation script.
- **Two separate material selections.**
  - *Tool bar material* (`config/materials.py`): density, Young's modulus and Poisson's ratio are filled in automatically. Density and Young's modulus enter the calculation exactly as in Version 3.
  - *Insert material / tool-tip material* (`config/inserts.py`): Coated Carbide, CBN, Ceramic (NTK JX1), PCD. Its catalogue recommendations are shown and compared with the operating point. **It is not currently included in the chatter calculation.**
- **Tool-bar reference guidance** (`config/tool_bar_reference.py`): maximum overhang and starting cutting speed by bar type. An overhang above the guidance produces a message, never a hard limit.
- **Simpler tables.** The material property table no longer has the Selectable and Note columns; the Parameters table no longer has the Source and Note columns. The provenance of every value is still stored in `config/parameters.py` (`PARAMETER_REGISTER`) and listed under [References](#references).
- **New sections in the app:** "Tool bar and insert reference data" and "References".
- **Science unchanged.** For identical inputs every numerical result (stability limit, eigenvalues, SLD, time response, spectrum, dynamic stiffness, MRR) is identical to Version 3. This was checked on 36 input combinations: both processes, all three tool-bar materials, three geometries and speeds, both internal tool types.

## 1. Python version

Tested with Python 3.12.3, Streamlit 1.67.0, Plotly 7.1.0, NumPy 2.5.5, SciPy 1.18.1 and pandas 3.1.1.
Python 3.10 or newer should work.

## 2. Installation

```bash
cd chatter_digital_twin_final
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate         # Linux / macOS
pip install -r requirements.txt
```

## 3. Running

```bash
streamlit run app.py
```

The app opens at <http://localhost:8501>.

To run the checks:

```bash
python -m pytest -q               # 105 tests (54 model + 25 Version 4 + 26 material tests)
python validation/validate.py     # 72 comparisons with the project PDF
```

## 4. Inputs

| Section | Input | Notes |
|---|---|---|
| Machine setup | Machining process: Boring / Milling | |
| Tool bar configuration | Tool bar material | Properties are taken from `config/materials.py` (listed in the "Material property table" expander) |
| Insert configuration | Insert material / tool-tip material | Guidance only; recommendations in the "Tool bar and insert reference data" expander |
| Machining parameters | Spindle speed, depth of cut, tool overhang L, tool diameter D, feed rate | L/D = L / D is calculated and shown; a short line appears if L/D exceeds the bar's overhang guideline. Feed unit: mm/rev (boring), mm/tooth (milling) |

Advanced model settings are in the sidebar (defaults from the project; normally unchanged).

## 5. Machining processes

| Process | Delay T | Cutting term Λ |
|---|---|---|
| Boring | 60 / N (one revolution) | Λ = K_eff · b, with K_eff a calibrated model parameter (fitted to the PDF table) |
| Milling | 60 / (N · N_t) (one tooth period) | Averaged tooth-by-tooth force, Λ = K_t · b · N_t/(4π) · \|α\| |

## 6. Damping-ratio data set (internal)

The measured damping ratios of the project (paper Table VI / project Fig. 1) exist for a solid bar and for a modified bar with a PU-rubber / silicone-oil / aluminium damper. The application uses the **modified (damped) bar** data for every tool-bar material (`damping` field in `config/materials.py`):

| L/D | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|
| ζ | 0.020 | 0.048 | 0.083 | 0.067 | 0.070 |

Between integer L/D values ζ is interpolated linearly; outside 4–8 it is held at the nearest end value. The "Custom ζ" sidebar option replaces this table.

## 7. Tool bar materials (dropdown)

| Material | Density [kg/m³] | Young's modulus [GPa] | Poisson's ratio | Damping data set | Chatter analysis |
|---|---|---|---|---|---|
| AISI 4340 Steel | 7850 | 209 | 0.30 | Project, modified bar | Yes |
| Steel, Damped | 7850 | 209 | 0.30 | Project, modified bar | Yes |
| Solid Carbide (Tungsten Carbide) | 15800 | 555 | 0.28 | Project, modified bar (reused) | Yes |
| Heavy Metal (Tungsten Alloy) | 17000 | 330.9 | 0.28 (approximate) | Project, modified bar (reused) | Yes |
| Carbide-Reinforced, Damped | not available | not available | not available | not specified | No: properties must be specified |
| Aluminium | 2710 | 70 | 0.33 | Project, modified bar (reused) | Yes |

Sources are stored per property in `config/materials.py`. Poisson's ratio is stored and exported but no equation of the model uses it. AISI 4340 Steel and Steel, Damped have the same body and the same damping data set, so they give the same results; the damper's effect is in the damping table, which the app already applies to every bar.

### How the tool-bar material reaches the model

```
Tool bar material  ->  config/materials.py  ->  density, E
  density            -> modal mass        m   = 0.2504 · ρ · (πD²/4) · L
  E and density      -> natural frequency f_n = f_n,ANSYS(L/D, D) · sqrt((E/ρ) / (E/ρ)_AISI4340)
  m, f_n             -> stiffness         k   = m · ω_n²
  m, k, ζ            -> damping c_s = 2ζ√(km), dynamic stiffness, eigenvalues, SLD, time response, FFT
```

A material enters this chain only if both density and Young's modulus are available (`config/parameters.py` builds the model's material table from complete records only). For AISI 4340 the frequency factor is exactly 1, so the project values are reproduced. The damping ratios were measured on the steel tool only; for the other bars the same ζ values are reused (damping for those materials: data unavailable).

Same geometry (L/D 7, D 25 mm, 1000 rpm, boring), from the equations above:

| Material | m [kg] | f_n [Hz] | k [MN/m] | b_lim [mm] |
|---|---|---|---|---|
| AISI 4340 Steel / Steel, Damped | 0.169 | 584.2 | 2.28 | 1.103 |
| Solid Carbide (Tungsten Carbide) | 0.340 | 671.0 (+14.9 %) | 6.04 | 2.474 |
| Heavy Metal (Tungsten Alloy) | 0.366 | 499.5 (−14.5 %) | 3.60 | 1.536 |
| Aluminium | 0.058 | 575.4 (−1.5 %) | 0.76 | 0.578 |

The frequency ratios are exactly √((E/ρ)/(E/ρ)_AISI4340); nothing is hard-coded.

## 8. Insert materials (guidance; not used in the calculation)

| Insert material | Application | Cutting speed | Feed | Depth of cut |
|---|---|---|---|---|
| Coated Carbide | Boring steel | 80–140 m/min | 0.1–0.4 mm/rev | 0.1–0.5 mm finishing; up to about 3–5 mm roughing on short, stiff bars. Starting point: 100–120 m/min, 0.2 mm/rev, 0.5–2 mm (subject to the stability limit) |
| CBN | Hardened steels (52–65 HRC), Hard cast steel, Cast iron, Hard nickel alloys | 170 m/min (hardened steel) | 0.05–0.3 mm/rev | 0.05–0.3 mm |
| Ceramic (NTK JX1) | Heat-resistant alloys | 180–480 m/min (heat-resistant alloys) | 0.15–0.3 mm/rev | 1–2.5 mm |
| PCD | Aluminium | Not available in supplied reference. The reference gives no single numerical value; spindle speed, tool length and chip control can be the limiting factors | Not available in supplied reference | Not available in supplied reference |
| Tungsten Carbide | Not available in supplied reference | Not available in supplied reference | Not available in supplied reference | Not available in supplied reference |

Insert materials have no structural properties in the application: the chatter model uses the bar's mass and stiffness.

Catalogue values apply to general turning and boring with short bars. For slender bars the stability limit from the chatter model governs.

**Why the insert does not change the chatter result.** The model uses one calibrated cutting gain (K_eff for boring, K_t for milling). The supplied references give no insert-specific cutting-force coefficients, so none are used and none were invented. The insert is stored with the inputs, exported with the results, and its recommendations are compared with the operating point:

- cutting speed V = π · D · N / 1000 [m/min], using the tool diameter D (in boring the bore diameter is slightly larger, so V is a close lower estimate);
- feed (boring only; the recommendations are per revolution);
- depth of cut.

Each comparison reports *within*, *below* or *above* the reference range, or "Not available in supplied reference".

## 9. Tool-bar reference guidance

| Bar material | Maximum overhang guidance | Starting cutting speed |
|---|---|---|
| Steel | 4 × bar diameter for turning | 90 m/min for long steel bars; 120 m/min for short steel bars with inserts |
| Heavy metal (tungsten alloy) | About 6:1 (value requires verification; no warning given) | No separate value supplied |
| Solid carbide | About 5–6 × bar diameter (warning above 6 × D) | 60 m/min for solid carbide bars with ground geometry |
| Steel, damped | Overhangs up to 10 × bar diameter are commonly addressed with damped boring bars | No separate value supplied |
| Carbide-reinforced, damped | 14 × bar diameter | No separate value supplied |

These are reference recommendations, not universal operating limits, and they never override the calculated stability limit. Mapping: AISI 4340 Steel → Steel, Steel, Damped → Steel, damped, Solid Carbide → Solid carbide, Heavy Metal → Heavy metal (no warning: no reliable limit), Carbide-Reinforced, Damped → its own row, Aluminium → none. Material properties are not stored in this table; they are only in `config/materials.py`.

## 10. Feed rate

| Process | Unit | Paper / project value |
|---|---|---|
| Boring | mm/rev | 0.2 mm/rev (paper Table III) |
| Milling | mm/tooth | 0.05 mm/tooth (project PDF) |

Feed enters the **material removal rate** only:
- boring: MRR = 13 cm³/min · (b/0.8)(N/1000)(f/0.2)
- milling: MRR = a_e · b · f_z · N_t · N

The source model does not define how the cutting coefficient depends on feed, so feed does not change the SLD, the stability limit or the eigenvalues. The app shows a note when a feed other than the calibration feed is entered.

## 11. Main outputs

- **Results table:** stability verdict (STABLE / CHATTER), growth rate Re(λ), Floquet multiplier |μ|, chatter frequency, stability limit and margin, natural frequency, static and dynamic stiffness, modal mass, damping (ζ, c_s, c_p), delay, material removal rate.
- **SLD:** maximum stable depth of cut against spindle speed, with the chatter region shaded and the operating point marked; optional extra L/D curves; an eigenvalue growth-rate map as a check; optimisation table (highest MRR at 80 % of the limit).
- **Displacement-time / vibration analysis:** simulated tool-tip displacement with its envelope; frequency spectrum of the virtual accelerometer signal and of the displacement; cross-check of semi-discretization, spectral method and time simulation.
- **Tool working, 3D view:** simple tool / workpiece / cutting-region model with exaggerated bending, an optional animation, and an optional STL/OBJ display.
- **Export Results:** a zip with the JSON summary (including tool-bar and insert material), the SLD as CSV and the time response as CSV.

## 12. Known limitations

- **Linear, single-mode model.** A chatter case grows without bound in the time simulation, which stops at 10⁴ × the initial disturbance.
- **L/D 5–7 frequencies are interpolated** between the printed L/D 4 and L/D 8 ANSYS values.
- **Boring cutting gain:** one calibrated model parameter fitted to the PDF table. Several validation checks therefore reproduce calibration data rather than test predictions.
- **Milling cutting gain:** fitted to the PDF's single 0.08 mm value, and the milling model reuses the boring bar's dynamics. Treat milling results as indicative.
- **Damping:** one data set (project modified bar) for every bar. Carbide, heavy-metal and aluminium bars reuse the steel tool's measured damping ratios.
- **Carbide-Reinforced, Damped:** not analysed until its effective properties are specified for the actual bar.
- **Insert material:** guidance only; not currently included in the calculation.
- **Feed:** affects MRR only.
- **Catalogue data** are for short bars and general turning/boring; several values could not be independently verified (see References).
- **Questionable source values:** the paper's L/D 5 solid ζ = 0.001 is inconsistent with its own 47.2 % improvement column; L/D 8 modified ζ = 0.007 in the paper versus 0.07 in the project PDF (the twin uses 0.07, which reproduces the project table).
- **No experimental validation of the twin yet.**

## Validation summary

- `validation/validate.py`: 72 of 72 project-PDF checks pass (unchanged from Version 3). They cover natural frequency and stiffness at L/D 4 and 8, process damping, 10 stability limits at 1000 rpm (within 3.3 %), 10 verdicts for the paper's 0.8 mm cut, the Figure 2 fits, the 646 Hz chatter frequency (eigenvalue and FFT) and the optimisation table.
- `tests/test_model.py` (54 tests): closed-form beam and chatter results, agreement of the three independent solution methods, project data, materials and feed.
- `tests/test_v5.py` (26 tests, material database): supplied values and per-property sources; one central definition; 555 GPa carbide; heavy metal distinct from tungsten carbide; damping separate and unchanged; Carbide-Reinforced, Damped refused without substitutes; AISI 4340 benchmark unchanged; each supplied bar runs the full pipeline (mass, f_n, k, damping, eigenvalues, verdict, SLD, time response, FFT) in boring and milling; m, f_n and k ratios follow from the data; inserts have no structural properties and do not change results; overhang warnings; export; GUI (no text under the dropdowns, recalculation on material change, all graphs render).
- `tests/test_v4.py` (25 tests): internal tool type gives the Version 3 results; tool-bar materials reach the model; the insert material leaves every chatter result unchanged (boring and milling); missing insert data stay marked as missing; table columns; export; a Streamlit AppTest run of the GUI (inputs, Run Analysis, insert and material change, process change and feed unit).

## Folder structure

```
chatter_digital_twin_final/
├── app.py                      Streamlit GUI
├── requirements.txt
├── README.md
├── .streamlit/config.toml      theme (light, sans-serif, one accent colour)
├── config/
│   ├── parameters.py           model constants, provenance (PARAMETER_REGISTER), PDF validation data
│   ├── materials.py            central material database (values, sources, damping configuration)
│   ├── inserts.py              insert-material recommendations
│   ├── tool_bar_reference.py   tool-bar overhang / speed guidance
│   └── references.py           reference list (GUI and README)
├── core/
│   ├── tool_model.py           L/D, m, f_n, k, ζ (material link here)
│   ├── dynamics.py             FRF, dynamic stiffness
│   ├── process_damping.py      c_p models
│   ├── chatter_model.py        Λ, T for boring and milling
│   ├── semi_discretization.py  eigenvalues / Floquet multiplier (primary method)
│   ├── eigenvalue_analysis.py  spectral + Newton (check method)
│   ├── stability.py            stability limit, SLD (D-subdivision)
│   ├── vibration.py            time integration, virtual accelerometer, FFT
│   ├── optimization.py         MRR at 80 % of the limit
│   ├── guidance.py             comparison with insert and overhang recommendations
│   ├── export.py               Export Results ZIP
│   └── analysis.py             one complete analysis run
├── visualization/              SLD, vibration/FFT, 3D scene, STL/OBJ loader
├── gui/components.py           inputs, tables, sidebar settings
├── tests/test_model.py, tests/test_v4.py, tests/test_v5.py
├── validation/validate.py      comparison with the project PDF
└── samples/sample_workpiece.stl
```

## References

Status: **Verified** = the page was found and shows the listed values; **Partly verified** = the page was found but some listed values could not be confirmed there; **Not verified** = no matching page could be identified; **Project document** = supplied project material, not available online.

| Organisation | Page or document | URL | Supports | Status |
|---|---|---|---|---|
| Project Group B31, KLSGIT Belagavi | Chatter in Slender Tools: Project Progress in Simple Words (project report) | No URL (not available online / not identified) | ANSYS natural frequencies, damping-ratio table, process damping, stability limits and validation targets (config/parameters.py) | Project document |
| Gopalakrishna H D, Shraddha A, G. V. Kulkarni (RVCE) | Enhancing Chatter Resistance in Deep Hole Boring ... Length-to-Diameter (L/D) Ratio, Table I Material Properties | No URL (not available online / not identified) | Tool-bar material density and Young's modulus (AISI 4340, tungsten carbide, aluminium); benchmark cut 1000 rpm, 0.8 mm, 0.2 mm/rev | Project document |
| Sandvik Coromant | Turning tool set-up | https://sandvik.coromant.com/en-us/knowledge/general-turning/tool-set-up | Maximum overhang: steel bars 4 × BD, carbide bars 6 × BD (turning); steel dampened bars 7–10 × BD | Verified |
| Sandvik Coromant | Silent Tools turning application guide | https://www.sandvik.coromant.com/en-gb/turning-appl-guide | Steel dampened bars up to 10 × BD; carbide-reinforced dampened bars 14 × BD | Verified |
| Sandvik Coromant | How to apply boring | https://www.sandvik.coromant.com/en-gb/knowledge/boring/how-to-apply-boring | Starting speeds for fine boring: 120 m/min short steel and carbide bars with inserts; 90 m/min long steel bars; 60 m/min solid carbide bars with ground geometry | Verified |
| Sandvik Coromant | Machining with long overhangs – Considerations | https://sandvik.coromant.com/en-us/knowledge/machine-tooling-solutions/tooling-considerations/long-overhangs | Vibration tendency above about 4 × D; damped bars for longer overhangs | Verified |
| Kennametal | Boring bar deflection (engineering calculator) | https://www.kennametal.com/en/resources/engineering-calculators/turning-calculators/boring-bar-deflection.html | Heavy-metal (tungsten alloy) modulus 48 × 10^6 psi = 330.9 GPa, used in the material database. Steel 30 × 10^6 psi listed there; the application uses the base paper's 209 GPa for steel and 555 GPa for carbide | Partly verified |
| Haas Automation | Carbide vs Steel Boring Bars (tooling information sheet, PDF) | https://www.haascnc.com/content/dam/haascnc/ecommerce-assets/linedrawings/lathe_tooling/id_toolholding/Carbide%20vs%20Steel%20Boring%20Bars.pdf | Overhang: carbide bars up to 5 × shank diameter, steel bars 3 × (more conservative than the Sandvik values used in the application) | Partly verified |
| Mitsubishi Materials | Boring bar PCLN – recommended cutting conditions (PDF) | https://www.mitsubishicarbide.net/contents/mht/enuk/manual/boring_PCLN.pdf | Coated carbide, carbon/alloy steel 180–350 HB, bars L/D < 3: 80–140 m/min, feed 0.1–0.4 mm/rev, depth up to 5.0 mm. The 105–190 m/min low-carbon steel range was not found | Partly verified |
| Mitsubishi Materials | CBN / PCD inserts – non-coated grades | https://www.mmc-carbide.com/us/technical_information/tec_turning_tools/tec_cbn_pcd_insert/grades/tec_cbn_pcd_non_coated | CBN grades for hardened steel. The 170 m/min, 0.05–0.3 mm/rev and 0.05–0.3 mm values were not found | Partly verified |
| NTK Cutting Tools | Roughing to semi-finishing of heat resistant alloys | BIDEMICS (JX1, JX3) | https://www.ntkcuttingtools.com/uk/products/hrsa/jx1jx3/index.html | JX1 for heat-resistant alloys: 180–480 m/min, depth 1.0–2.5 mm (this page lists feed 0.12–0.27 mm/rev) | Verified |
| NTK Cutting Tools | BIDEMICS catalogue (PDF) | https://ntkcuttingtools.com/us/media/download/image/pdf/BIDEMICS_ver3.pdf | JX1 roughing: 180–480 m/min, feed 0.15–0.30 mm/rev, depth 1.0–2.5 mm | Verified |
| BIG DAISHOWA | Boring Tools Cutting Data Tables | https://catalog.bigdaishowa.com/view/853396 | PCD on aluminium: maximum cutting speed usually limited by spindle speed, tool length or chip control rather than by the tool material | Verified |
| C.T.E.M.A.G. (as named in the supplied material) | Not identified. Possibly Cutting Tool Engineering magazine (ctemag.com) | No URL (not available online / not identified) | Supplied as a source for bar-material guidance (heavy-metal overhang about 6:1). No matching page could be identified | Not verified |

### Verification of the supplied values

Insert materials:

| Insert material | Verification |
|---|---|
| Coated Carbide | 80–140 m/min, 0.1–0.4 mm/rev and up to 5.0 mm (steel, bars with L/D < 3) confirmed in the Mitsubishi Materials boring-bar table. Finishing range and starting point: supplied with the final requirements. |
| CBN | CBN grades for hardened steel confirmed in Mitsubishi Materials grade pages. The 170 m/min, feed and depth values: value requires verification. |
| Ceramic (NTK JX1) | 180–480 m/min, 0.15–0.30 mm/rev and 1.0–2.5 mm confirmed in NTK BIDEMICS material (one NTK regional page lists feed 0.12–0.27 mm/rev). |
| PCD | Statement on limiting factors confirmed in the BIG DAISHOWA boring cutting-data tables. Feed and depth of cut: data unavailable. |
| Tungsten Carbide | Insert material of the base paper (CTC 2135, CCMT 09T304). Cutting speed, feed and depth of cut: not available in supplied reference. |

Tool-bar guidance:

| Bar material | Verification |
|---|---|
| Steel | Overhang and speeds confirmed (Sandvik Coromant). Haas gives 3 × shank diameter for steel bars. |
| Heavy metal (tungsten alloy) | About 6:1: value requires verification, so no overhang warning is given for heavy-metal bars. Modulus 330.9 GPa = 48 × 10^6 psi (Kennametal). |
| Solid carbide | 6 × D and 60 m/min confirmed (Sandvik Coromant); Haas gives 5 × shank diameter for carbide bars. Warning above 6 × D. |
| Steel, damped | 10 × bar diameter confirmed (Sandvik Coromant Silent Tools; one Sandvik table gives 7–10 ×). |
| Carbide-reinforced, damped | 14 × bar diameter confirmed (Sandvik Coromant Silent Tools). |

Values supplied directly in the project material (paper Table I densities and moduli, project damping table, ANSYS frequencies, calibrated cutting gains) are documented in `config/parameters.py` and `config/materials.py`. Manufacturer pages were checked online in December 2026; catalogue values can change between editions.
