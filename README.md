# Chatter Digital Twin, Version 5

*Digital-twin-based mathematical modelling and numerical analysis of tool-workpiece
interface-induced chatter in slender tools for end milling and deep-hole boring*
(Group B31, KLSGIT Belagavi; guide: Prof. Gourav Vivek Kulkarni)

The application solves the project's regenerative chatter model:

```
m x'' + c x' + (k + Λ) x − Λ x(t − T) = 0
```

and shows the result as a stability lobe diagram (SLD), a displacement-time
response and a frequency spectrum (virtual accelerometer).

## What changed in Version 5

- **Tool-bar dropdown extended to seven materials:** AISI 4340 Alloy Steel, Aluminium, Steel, Heavy Metal (Tungsten Alloy), Solid Carbide, Steel, Damped, and Carbide-Reinforced, Damped (`config/materials.py`, `TOOL_BAR_MATERIALS`).
- **Tungsten Carbide moved to the insert dropdown.** In the paper it is the insert material. Its record (15800 kg/m³, 555 GPa, 0.28) stays unchanged in `config/materials.py` and is shown in the insert configuration. Tungsten Carbide (the insert) and Heavy Metal (a tungsten alloy bar) are separate entries.
- **Missing properties are handled explicitly.** The supplied tool-bar reference gives Young's modulus only. Density and Poisson's ratio of the five added bars are not in the supplied reference, so they are shown as "Not available in supplied reference" and no value is taken from steel or another material. The chatter model needs density (modal mass, natural frequency) and Young's modulus (natural frequency, stiffness), so for those five bars the app explains which property is missing, disables Run Analysis and shows no numbers. Adding a sourced density in `config/materials.py` makes a bar computable with no other change.
- **Science unchanged.** AISI 4340 and Aluminium (and Tungsten Carbide, still accepted by the engine) give results identical to Version 4 for identical inputs: checked on 36 input combinations, 0 differing values.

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
cd chatter_digital_twin_v5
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
python -m pytest -q               # 103 tests (54 model + 23 Version 4 + 26 Version 5 tests)
python validation/validate.py     # 72 comparisons with the project PDF
```

## 4. Inputs

| Section | Input | Notes |
|---|---|---|
| Machine setup | Machining process: Boring / Milling | |
| Tool bar configuration | Tool bar material | Density, Young's modulus and Poisson's ratio are shown automatically |
| Insert configuration | Insert material / tool-tip material | Application, cutting speed, feed and depth recommendations are shown automatically |
| Machining parameters | Spindle speed, depth of cut, tool overhang L, tool diameter D, feed rate | L/D = L / D is calculated and shown. Feed unit: mm/rev (boring), mm/tooth (milling) |

Advanced model settings are in the sidebar (defaults from the project; normally unchanged).

## 5. Machining processes

| Process | Delay T | Cutting term Λ |
|---|---|---|
| Boring | 60 / N (one revolution) | Λ = K_eff · b, with K_eff a calibrated model parameter (fitted to the PDF table) |
| Milling | 60 / (N · N_t) (one tooth period) | Averaged tooth-by-tooth force, Λ = K_t · b · N_t/(4π) · \|α\| |

## 6. Damping-ratio data set (internal)

The measured damping ratios of the project (paper Table VI / project Fig. 1) exist for a solid bar and for a modified bar with a PU-rubber / silicone-oil / aluminium damper. Versions 4 and 5 use the **modified (damped) bar** data:

| L/D | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|
| ζ | 0.020 | 0.048 | 0.083 | 0.067 | 0.070 |

Between integer L/D values ζ is interpolated linearly; outside 4–8 it is held at the nearest end value. The "Custom ζ" sidebar option replaces this table.

## 7. Tool bar materials (dropdown)

| Material | Density [kg/m³] | Young's modulus [GPa] | Poisson's ratio | Chatter analysis |
|---|---|---|---|---|
| AISI 4340 Alloy Steel | 7850 | 209 | 0.30 | Yes |
| Aluminium | 2710 | 70 | 0.33 | Yes |
| Steel | Not available in supplied reference | 206.8 | Not available in supplied reference | No: density missing |
| Heavy Metal (Tungsten Alloy) | Not available in supplied reference | 330.9 | Not available in supplied reference | No: density missing |
| Solid Carbide | Not available in supplied reference | About 620 (value requires verification) | Not available in supplied reference | No: density missing |
| Steel, Damped | Not available in supplied reference | 206.8 (same as steel) | Not available in supplied reference | No: density missing |
| Carbide-Reinforced, Damped | Not available in supplied reference | Not available in supplied reference | Not available in supplied reference | No: density and modulus missing |

AISI 4340 and Aluminium: density and Young's modulus from the benchmark paper's Table I (kg/mm³ × 10⁹ → kg/m³, MPa ÷ 1000 → GPa). The Poisson's ratios are displayed only: no equation of the model uses them, and their source is not recorded in the project material (value requires verification). The added bars: Young's modulus from the supplied tool-bar reference table (section 9).

Tungsten Carbide (15800 kg/m³, 555 GPa, 0.28, paper Table I) is kept in the database and is selected in the insert configuration (section 8).

### How the tool-bar material reaches the model

```
Tool bar material  ->  config/materials.py  ->  density, E
  density            -> modal mass        m   = 0.2504 · ρ · (πD²/4) · L
  E and density      -> natural frequency f_n = f_n,ANSYS(L/D, D) · sqrt((E/ρ) / (E/ρ)_AISI4340)
  m, f_n             -> stiffness         k   = m · ω_n²
  m, k, ζ            -> damping c_s = 2ζ√(km), dynamic stiffness, eigenvalues, SLD, time response, FFT
```

A material enters this chain only if both density and Young's modulus are available (`config/parameters.py` builds the model's material table from complete records only). For AISI 4340 the frequency factor is exactly 1, so the project values are reproduced. The damping ratios were measured on the steel tool only; for tungsten carbide and aluminium the same ζ values are reused and the app says so (damping for those materials: data unavailable). Tungsten carbide is the insert material in the paper and aluminium is the damper rod; as boring-bar materials both are hypothetical.

## 8. Insert materials (guidance; not used in the calculation)

| Insert material | Application | Cutting speed | Feed | Depth of cut |
|---|---|---|---|---|
| Coated Carbide | Steel, Low-carbon steel, Boring steel, 180–350 HB | 105–190 m/min (low-carbon steel, depending on grade); 80–140 m/min (steel 180–350 HB) | 0.1–0.4 mm/rev | up to 5 mm (short bars) |
| CBN | Hardened steels (52–65 HRC), Hard cast steel, Cast iron, Hard nickel alloys | 170 m/min (hardened steel) | 0.05–0.3 mm/rev | 0.05–0.3 mm |
| Ceramic (NTK JX1) | Heat-resistant alloys | 180–480 m/min (heat-resistant alloys) | 0.15–0.3 mm/rev | 1–2.5 mm |
| PCD | Aluminium | Not available in supplied reference. The reference gives no single numerical value; spindle speed, tool length and chip control can be the limiting factors | Not available in supplied reference | Not available in supplied reference |
| Tungsten Carbide | Not available in supplied reference | Not available in supplied reference | Not available in supplied reference | Not available in supplied reference |

Tungsten Carbide also shows its material properties from the project database: density 15800 kg/m³, Young's modulus 555 GPa, Poisson's ratio 0.28 (paper Table I, where it is the insert material).

Catalogue values apply to general turning and boring with short bars. For slender bars the stability limit from the chatter model governs.

**Why the insert does not change the chatter result.** The model uses one calibrated cutting gain (K_eff for boring, K_t for milling). The supplied references give no insert-specific cutting-force coefficients, so none are used and none were invented. The insert is stored with the inputs, exported with the results, and its recommendations are compared with the operating point:

- cutting speed V = π · D · N / 1000 [m/min], using the tool diameter D (in boring the bore diameter is slightly larger, so V is a close lower estimate);
- feed (boring only; the recommendations are per revolution);
- depth of cut.

Each comparison reports *within*, *below* or *above* the reference range, or "Not available in supplied reference".

## 9. Tool-bar reference guidance

| Bar material | Young's modulus [GPa] | Maximum overhang guidance | Starting cutting speed |
|---|---|---|---|
| Steel | 206.8 | 4 × bar diameter for turning | 90 m/min for long steel bars; 120 m/min for short steel bars with inserts |
| Heavy metal (tungsten alloy) | 330.9 | About 6:1 | No separate value supplied |
| Solid carbide | About 620 | 6 × bar diameter | 60 m/min for solid carbide bars with ground geometry |
| Steel, damped | Same as steel | Overhangs up to 10 × bar diameter are commonly addressed with damped boring bars | No separate value supplied |
| Carbide-reinforced, damped | Not available | 14 × bar diameter | No separate value supplied |

These are reference recommendations, not universal operating limits. The app compares the entered L/D with the row that matches the selected bar material (AISI 4340 and Steel → Steel, Heavy Metal → Heavy metal, Solid Carbide → Solid carbide, each damped bar → its own row; no row for aluminium) and, for undamped steel and carbide bars, mentions the damped-bar value. All of these bars are selectable as tool-bar material; the chatter analysis runs only where density and Young's modulus are available. The damping ratios used by the model are the project's measured values for its damped AISI 4340 bar; damping data for the other bars are not available. The reference modulus for steel (206.8 GPa) differs slightly from the 209 GPa used in the calculation (paper Table I).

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
- **Damping:** one internal data set (modified bar). Tungsten carbide and aluminium reuse the steel tool's measured damping ratios.
- **Insert material:** guidance only; not currently included in the calculation.
- **Feed:** affects MRR only.
- **Catalogue data** are for short bars and general turning/boring; several values could not be independently verified (see References).
- **Questionable source values:** the paper's L/D 5 solid ζ = 0.001 is inconsistent with its own 47.2 % improvement column; L/D 8 modified ζ = 0.007 in the paper versus 0.07 in the project PDF (the twin uses 0.07, which reproduces the project table).
- **No experimental validation of the twin yet.**

## Validation summary

- `validation/validate.py`: 72 of 72 project-PDF checks pass (unchanged from Version 3). They cover natural frequency and stiffness at L/D 4 and 8, process damping, 10 stability limits at 1000 rpm (within 3.3 %), 10 verdicts for the paper's 0.8 mm cut, the Figure 2 fits, the 646 Hz chatter frequency (eigenvalue and FFT) and the optimisation table.
- `tests/test_model.py` (54 tests): closed-form beam and chatter results, agreement of the three independent solution methods, project data, materials and feed.
- `tests/test_v5.py` (26 tests): tool-bar and insert dropdown contents; Tungsten Carbide moved with its record kept and kept distinct from Heavy Metal; AISI 4340 results equal the Version 4 values; AISI 4340 and Aluminium drive the whole pipeline (mass, stiffness, f_n, damping, eigenvalues, SLD, time response, FFT) in boring and milling; the five bars without a density are refused with a message naming the missing property and no substitute values; overhang guidance for every bar; a Streamlit AppTest run (Run Analysis disabled and no results shown for incomplete bars, all graphs render for complete ones).
- `tests/test_v4.py` (23 tests): internal tool type gives the Version 3 results; tool-bar materials reach the model; the insert material leaves every chatter result unchanged (boring and milling); missing insert data stay marked as missing; table columns; export; a Streamlit AppTest run of the GUI (inputs, Run Analysis, insert and material change, process change and feed unit).

## Folder structure

```
chatter_digital_twin_v5/
├── app.py                      Streamlit GUI
├── requirements.txt
├── README.md
├── .streamlit/config.toml      theme (light, sans-serif, one accent colour)
├── config/
│   ├── parameters.py           model constants, provenance (PARAMETER_REGISTER), PDF validation data
│   ├── materials.py            material database (paper Table I) and tool-bar dropdown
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
| Kennametal | Boring bar deflection (engineering calculator) | https://www.kennametal.com/en/resources/engineering-calculators/turning-calculators/boring-bar-deflection.html | Modulus of elasticity: steel 30 × 10^6 psi (206.8 GPa), heavy metal 48 × 10^6 psi (330.9 GPa). Carbide about 620 GPa (90 × 10^6 psi) not confirmed: a Kennametal page lists 80 × 10^6 psi | Partly verified |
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
| Coated Carbide | 80–140 m/min, 0.1–0.4 mm/rev and up to 5.0 mm (180–350 HB steel, bars with L/D < 3) confirmed in the Mitsubishi Materials boring-bar table. 105–190 m/min for low-carbon steel: value requires verification. |
| CBN | CBN grades for hardened steel confirmed in Mitsubishi Materials grade pages. The 170 m/min, feed and depth values: value requires verification. |
| Ceramic (NTK JX1) | 180–480 m/min, 0.15–0.30 mm/rev and 1.0–2.5 mm confirmed in NTK BIDEMICS material (one NTK regional page lists feed 0.12–0.27 mm/rev). |
| PCD | Statement on limiting factors confirmed in the BIG DAISHOWA boring cutting-data tables. Feed and depth of cut: data unavailable. |
| Tungsten Carbide | Density 15800 kg/m³, Young's modulus 555 GPa and Poisson's ratio 0.28 from the project material database (paper Table I, insert material). Cutting speed, feed and depth of cut: not available in supplied reference. |

Tool-bar guidance:

| Bar material | Verification |
|---|---|
| Steel | Overhang and speeds confirmed (Sandvik Coromant). 206.8 GPa = 30 × 10^6 psi (Kennametal). Haas gives 3 × shank diameter for steel bars. |
| Heavy metal (tungsten alloy) | 330.9 GPa = 48 × 10^6 psi (Kennametal). About 6:1: value requires verification. |
| Solid carbide | Overhang and speed confirmed (Sandvik Coromant). About 620 GPa: value requires verification (a Kennametal page lists 80 × 10^6 psi ≈ 552 GPa). Haas gives 5 × shank diameter for carbide bars. |
| Steel, damped | 10 × bar diameter confirmed (Sandvik Coromant Silent Tools; one Sandvik table gives 7–10 ×). |
| Carbide-reinforced, damped | 14 × bar diameter confirmed (Sandvik Coromant Silent Tools). |

Values supplied directly in the project material (paper Table I densities and moduli, project damping table, ANSYS frequencies, calibrated cutting gains) are documented in `config/parameters.py` and `config/materials.py`. Manufacturer pages were checked online in December 2026; catalogue values can change between editions.
