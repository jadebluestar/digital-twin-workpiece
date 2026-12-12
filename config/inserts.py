"""
config/inserts.py
=================

Insert (tool-tip) material database - Version 4.

The insert is the replaceable cutting edge clamped to the tool bar.  It is a
DIFFERENT component from the tool bar (config/materials.py): the bar's density
and Young's modulus set the tool's mass, stiffness and natural frequency; the
insert does not.

How the insert enters the application
-------------------------------------
* It is stored with the inputs and exported with the results.
* Its catalogue recommendations (cutting speed, feed, depth of cut) are listed
  in the reference-data section and compared with the entered operating point
  as GUIDANCE (core/guidance.py).  The calculated stability limit governs the
  permitted depth of cut.
* It is NOT CURRENTLY INCLUDED IN THE CHATTER CALCULATION.  The chatter model
  uses one calibrated cutting gain (K_eff for boring, K_t for milling, see
  config/parameters.py).  The supplied references give no insert-specific
  cutting-force coefficients, so none are used and none are invented.

Data
----
Values are the ones supplied with the Version 4 requirements.  Each entry lists
the references (config/references.py) that support it and states which values
could not be confirmed there.  A value that is not given in the supplied
reference is stored as None and shown as NOT_AVAILABLE; it is never filled in.

Catalogue machining data are written for general turning and boring with SHORT
bars.  For a slender bar the stability limit predicted by the chatter model is
the governing depth-of-cut limit.
"""
from __future__ import annotations

from dataclasses import dataclass

from config.materials import NOT_AVAILABLE  # noqa: E402  (one shared wording)
SHORT_BAR_NOTE = ("Catalogue values apply to general turning and boring with short bars. "
                  "For slender bars the stability limit from the chatter model governs.")


@dataclass(frozen=True)
class SpeedRecommendation:
    """Recommended cutting speed for one application [m/min].

    v_min == v_max means a single reference value (not a range).
    """
    application: str
    v_min: float
    v_max: float

    @property
    def is_single_value(self) -> bool:
        return self.v_min == self.v_max

    def text(self) -> str:
        rng = (f"{self.v_min:g} m/min" if self.is_single_value
               else f"{self.v_min:g}–{self.v_max:g} m/min")
        return f"{rng} ({self.application})"


@dataclass(frozen=True)
class InsertMaterial:
    name: str
    applications: tuple[str, ...]
    cutting_speeds: tuple[SpeedRecommendation, ...]   # empty -> not available
    speed_note: str                                   # shown when no numerical value exists
    feed_mm_rev: tuple[float, float] | None           # (min, max) [mm/rev]; None -> not available
    depth_mm: tuple[float | None, float] | None       # (min or None for "up to", max) [mm]
    depth_note: str
    reference_ids: tuple[str, ...]
    verification: str                                 # what could / could not be confirmed
    starting_point: str = ""                          # practical starting values (text)
    # The insert has no structural properties here on purpose: density, Young's
    # modulus and Poisson's ratio of the insert are NOT USED by the chatter model,
    # which takes the mass and stiffness of the tool bar (config/materials.py).

    # ---- formatted text for the GUI and export -----------------------------------
    def application_text(self) -> str:
        return ", ".join(self.applications) if self.applications else NOT_AVAILABLE

    def speed_text(self) -> str:
        if not self.cutting_speeds:
            return NOT_AVAILABLE + (f". {self.speed_note}" if self.speed_note else "")
        return "; ".join(s.text() for s in self.cutting_speeds)

    def feed_text(self) -> str:
        if self.feed_mm_rev is None:
            return NOT_AVAILABLE
        lo, hi = self.feed_mm_rev
        return f"{lo:g}–{hi:g} mm/rev"

    def depth_text(self) -> str:
        if self.depth_mm is None:
            return NOT_AVAILABLE
        lo, hi = self.depth_mm
        base = f"up to {hi:g} mm" if lo is None else f"{lo:g}–{hi:g} mm"
        return base + (f" ({self.depth_note})" if self.depth_note else "")

    def speed_envelope(self) -> tuple[float, float] | None:
        """Lowest and highest recommended speed over all applications [m/min]."""
        if not self.cutting_speeds:
            return None
        return (min(s.v_min for s in self.cutting_speeds),
                max(s.v_max for s in self.cutting_speeds))

    def as_dict(self) -> dict:
        return {"insert_material": self.name,
                "application": self.application_text(),
                "cutting_speed": self.speed_text(),
                "feed": self.feed_text(),
                "depth_of_cut": self.depth_text()}


INSERT_MATERIALS: dict[str, InsertMaterial] = {
    "Coated Carbide": InsertMaterial(
        name="Coated Carbide",
        applications=("Boring steel",),
        cutting_speeds=(SpeedRecommendation("boring steel", 80.0, 140.0),),
        speed_note="",
        feed_mm_rev=(0.1, 0.4),
        depth_mm=(0.1, 5.0),
        depth_note="0.1–0.5 mm finishing; up to about 3–5 mm roughing on short, stiff bars",
        reference_ids=("MITSUBISHI_PCLN",),
        verification="80–140 m/min, 0.1–0.4 mm/rev and up to 5.0 mm (steel, bars with "
                     "L/D < 3) confirmed in the Mitsubishi Materials boring-bar table. "
                     "Finishing range and starting point: supplied with the final requirements.",
        starting_point="100–120 m/min, 0.2 mm/rev, 0.5–2 mm depth of cut (subject to the "
                       "stability limit)",
    ),
    "CBN": InsertMaterial(
        name="CBN",
        applications=("Hardened steels (52–65 HRC)", "Hard cast steel", "Cast iron",
                      "Hard nickel alloys"),
        cutting_speeds=(SpeedRecommendation("hardened steel", 170.0, 170.0),),
        speed_note="",
        feed_mm_rev=(0.05, 0.3),
        depth_mm=(0.05, 0.3),
        depth_note="",
        reference_ids=("MITSUBISHI_CBN",),
        verification="CBN grades for hardened steel confirmed in Mitsubishi Materials grade "
                     "pages. The 170 m/min, feed and depth values: value requires verification.",
    ),
    "Ceramic (NTK JX1)": InsertMaterial(
        name="Ceramic (NTK JX1)",
        applications=("Heat-resistant alloys",),
        cutting_speeds=(SpeedRecommendation("heat-resistant alloys", 180.0, 480.0),),
        speed_note="",
        feed_mm_rev=(0.15, 0.30),
        depth_mm=(1.0, 2.5),
        depth_note="",
        reference_ids=("NTK_JX1", "NTK_BIDEMICS_PDF"),
        verification="180–480 m/min, 0.15–0.30 mm/rev and 1.0–2.5 mm confirmed in NTK "
                     "BIDEMICS material (one NTK regional page lists feed 0.12–0.27 mm/rev).",
    ),
    "PCD": InsertMaterial(
        name="PCD",
        applications=("Aluminium",),
        cutting_speeds=(),
        speed_note=("The reference gives no single numerical value; spindle speed, tool "
                    "length and chip control can be the limiting factors"),
        feed_mm_rev=None,
        depth_mm=None,
        depth_note="",
        reference_ids=("BIG_DAISHOWA_CUTTING_DATA",),
        verification="Statement on limiting factors confirmed in the BIG DAISHOWA boring "
                     "cutting-data tables. Feed and depth of cut: data unavailable.",
    ),
    # Insert-grade tungsten carbide (uncoated).  Not the tool-bar material
    # "Solid Carbide (Tungsten Carbide)": the insert's structural properties are
    # not used.  No machining recommendations were supplied.
    "Tungsten Carbide": InsertMaterial(
        name="Tungsten Carbide",
        applications=(),
        cutting_speeds=(),
        speed_note="",
        feed_mm_rev=None,
        depth_mm=None,
        depth_note="",
        reference_ids=("BENCHMARK_PAPER",),
        verification="Insert material of the base paper (CTC 2135, CCMT 09T304). Cutting "
                     "speed, feed and depth of cut: not available in supplied reference.",
    ),
}

DEFAULT_INSERT_MATERIAL = "Coated Carbide"


def get_insert_material(name: str) -> InsertMaterial:
    """Look up an insert material by name (raises KeyError with the valid names)."""
    try:
        return INSERT_MATERIALS[name]
    except KeyError as exc:
        raise KeyError(f"Unknown insert material '{name}'. "
                       f"Available: {list(INSERT_MATERIALS)}") from exc
