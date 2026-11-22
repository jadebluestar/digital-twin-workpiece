# Chatter Digital Twin, Version 3

*Digital-twin-based mathematical modelling and numerical analysis of tool-workpiece
interface-induced chatter in slender tools for end milling and deep-hole boring*
(Group B31, KLSGIT Belagavi; guide: Prof. Gourav Vivek Kulkarni)

The application solves the project's regenerative chatter model:

```
m x'' + c x' + (k + Λ) x − Λ x(t − T) = 0
```

and shows the result as a stability lobe diagram (SLD), a displacement-time
response and a frequency spectrum (virtual accelerometer).

## What changed in Version 3

- **New interface.** Inputs on the left, SLD and vibration analysis on the right, the 3D view in a collapsible section. Plain system font, one accent colour, no icons.
- **Tool material is an input.** Density and Young's modulus are filled in automatically from a material database and passed into the model (see "Material-property behaviour").
- **Feed rate is an input.** Its unit follows the process: mm/rev for boring, mm/tooth for milling.
- **Geometry inputs.** Tool overhang L and diameter D are entered; L/D = L / D is calculated and shown.
- **Science unchanged.** The equation, eigenvalue solvers, stability criterion, process damping, dynamic stiffness, SLD, vibration model and FFT are the same as Version 2. The only addition is the material link, described below.

## 1. Python version

Tested with Python 3.13.18, Streamlit 1.67, Plotly 7.1, NumPy 2.5, SciPy 1.18 and pandas 3.0.
Python 3.10 or newer should work.

## 2. Installation

```bash
cd chatter_digital_twin_v3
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
python -m pytest -q               # 54 tests
python validation/validate.py     # 72 comparisons with the project PDF
```

## 4. Machining processes

| Process | Delay T | Cutting term Λ |
|---|---|---|
| Boring | 60 / N (one revolution) | Λ = K_eff · b, with K_eff calibrated to the PDF table |
| Milling | 60 / (N · N_t) (one tooth period) | Averaged tooth-by-tooth force, Λ = K_t · b · N_t/(4π) · \|α\| |

## 5. Tool types

| Tool | Description | Damping ratio ζ |
|---|---|---|
| Solid | Standard AISI 4340 boring bar | Measured, per L/D (paper Table VI / project Fig. 1) |
| Modified | Same bar with a PU-rubber / silicone-oil / aluminium damper | Measured, per L/D |

## 6. Available tool materials

The source is the benchmark paper's Table I (values copied unchanged). They are stored in `config/materials.py`.

| Material | Density [kg/m³] | Young's modulus [GPa] | Role in the paper |
|---|---|---|---|
| AISI 4340 Alloy Steel | 7850 | 209 | Boring-bar body (reference material) |
| Tungsten Carbide | 15800 | 555 | Insert material; used here as a hypothetical carbide bar |
| Aluminium | 2710 | 70 | Damper rod; used here as a hypothetical aluminium tool |

Reference only (not selectable as tool material):

| Material | Density [kg/m³] | Young's modulus | Note |
|---|---|---|---|
| PU Rubber | 31.9 | 0.049 MPa | **SOURCE VALUE REQUIRES VERIFICATION**: 3.19E-08 kg/mm³ is far below typical solid polyurethane. MATERIAL PROPERTY NOT CURRENTLY USED BY SOURCE MODEL. |
| Silicone oil (1000 cSt) | 971 | – | MATERIAL PROPERTY NOT CURRENTLY USED BY SOURCE MODEL |

## 7. Material-property behaviour

The selected material flows through the model as follows:

```
Tool material  ->  config/materials.py  ->  density, E
  density            -> modal mass        m   = 0.2504 · ρ · (πD²/4) · L     ("mass from tool size")
  E and density      -> natural frequency f_n = f_n,ANSYS(L/D, D) · sqrt((E/ρ) / (E/ρ)_AISI4340)
  m, f_n             -> stiffness         k   = m · ω_n²
  m, k, ζ            -> damping c_s = 2ζ√(km), dynamic stiffness, eigenvalues, SLD, time response, FFT
```

**This is the only scientific change in Version 3.**

1. **What changed:** the natural frequency is multiplied by sqrt((E/ρ) / (E/ρ)_AISI4340), and the mass uses the selected density.
2. **Why:** the project's ANSYS frequencies (1760 Hz at L/D 4, 449 Hz at L/D 8) were computed for the AISI 4340 bar. A different tool material needs its own frequency.
3. **Source equation:** the Euler–Bernoulli cantilever, f_n = (1.875²/2π)·√(EI/(ρAL⁴)). For identical geometry this gives f_n ∝ √(E/ρ), and therefore k = m·ω_n² ∝ E, which matches k = 3EI/L³.
4. **Inputs that now affect it:** tool material (density, Young's modulus).

For AISI 4340 the factor is exactly 1, so all project values and validation results are unchanged.

Not covered by the source: the damping ratios were measured on the steel tool only. For tungsten carbide and aluminium the same ζ values are reused, and the app displays a note saying so. Damping for those materials is INFORMATION MISSING FROM SOURCE.

## 8. Feed-rate units

| Process | Unit | Paper / project value |
|---|---|---|
| Boring | mm/rev | 0.2 mm/rev (paper Table III) |
| Milling | mm/tooth | 0.05 mm/tooth (project PDF) |

The label and default value change automatically with the process.

Feed enters the **material removal rate**:
- boring: MRR = 13 cm³/min · (b/0.8)(N/1000)(f/0.2)
- milling: MRR = a_e · b · f_z · N_t · N

The source model does not define how the cutting coefficient depends on feed. The stability results (SLD, limit, eigenvalues) therefore use the coefficient calibrated at the paper's feed, and the app shows a note when a different feed is entered. No feed equation was invented.

## 9. Main outputs

- **Results table:**
  - stability verdict (STABLE / CHATTER)
  - growth rate Re(λ) and Floquet multiplier |μ|
  - chatter frequency
  - stability limit and margin
  - natural frequency, static and dynamic stiffness, modal mass
  - damping (ζ, c_s, c_p), delay, material removal rate
- **SLD:**
  - maximum stable depth of cut against spindle speed
  - stability boundary, with the chatter region shaded
  - solid and modified tool curves
  - the operating point marked STABLE or CHATTER
  - an eigenvalue growth-rate map as a check
  - optimisation table (highest MRR at 80 % of the limit)
- **Displacement-time / vibration analysis:**
  - simulated tool-tip displacement, with the envelope showing growth or decay
  - frequency spectrum of the virtual accelerometer signal and of the displacement
  - cross-check of semi-discretization, spectral method and time simulation
- **Tool working, 3D view:** simple tool / workpiece / cutting-region model with exaggerated bending, an optional animation, and an optional STL/OBJ display.
- **Export Results:** a zip containing the JSON summary, the SLD as CSV and the time response as CSV.

## 10. Known limitations

- **Linear, single-mode model.** A chatter case grows without bound in the time simulation, which stops at 10⁴ × the initial disturbance.
- **L/D 5–7 frequencies are interpolated.** Natural frequencies are interpolated between the printed L/D 4 and L/D 8 ANSYS values.
- **Boring cutting gain:** one constant fitted to the PDF table.
- **Milling cutting gain:** fitted to the PDF's single 0.08 mm value. Treat half-immersion milling as indicative.
- **Other tool materials:** tungsten carbide and aluminium use the steel tool's measured damping ratios, and they are hypothetical as boring-bar materials.
- **Feed:** affects MRR only (see section 8).
- **Questionable source values** (see the project notes):
  - the paper's L/D 5 solid ζ = 0.001 is inconsistent with its own 47.2 % improvement column
  - L/D 8 modified ζ = 0.007 in the paper versus 0.07 in the project PDF; the twin uses 0.07, which reproduces the project table
- **No experimental validation of the twin yet.**

## Validation summary

The project-PDF checks are unchanged from Version 2: 72 of 72 pass. They include:

- natural frequency and stiffness at L/D 4 and 8
- process damping
- 10 stability limits at 1000 rpm (within 3.3 %)
- 10 verdicts for the paper's 0.8 mm cut
- the Figure 2 fits
- the 646 Hz chatter frequency (eigenvalue and FFT)
- the optimisation table

Version 3 tests (`tests/test_model.py`) also check that:

- the material database matches Table I
- AISI 4340 leaves the project values unchanged
- m ∝ ρ, f_n ∝ √(E/ρ) and k ∝ E
- the selected material reaches the results
- feed changes MRR but not the stability limit

## Folder structure

```
chatter_digital_twin_v3/
├── app.py                      Streamlit GUI (Version 3 layout)
├── requirements.txt
├── README.md
├── .streamlit/config.toml      theme (light, sans-serif, one accent colour)
├── config/
│   ├── parameters.py           model constants, provenance, PDF validation data
│   └── materials.py            material database (paper Table I)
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
│   └── analysis.py             one complete analysis run
├── visualization/              SLD, vibration/FFT, 3D scene, STL/OBJ loader
├── gui/components.py           inputs, results table, sidebar settings
├── tests/test_model.py
├── validation/validate.py      comparison with the project PDF
└── samples/sample_workpiece.stl
```
