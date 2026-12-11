"""
core/export.py
==============

"Export Results" ZIP (moved out of app.py in Version 4 so it can be tested
without Streamlit).  Contents are unchanged from Version 3 apart from the
Version 4 fields of summary_dict (tool-bar and insert material) and the SLD
column labels, which no longer contain the internal tool type.

    results_summary.json   summary_dict + feed unit + model settings
    sld.csv                spindle speed, b_lim and chatter frequency per curve
    time_response.csv      t, x, v, a of the time simulation
"""
from __future__ import annotations

import io
import json
import zipfile

import pandas as pd

from config.parameters import FEED_UNITS, MISSING
from core.analysis import AnalysisResult, summary_dict, display_curves


def export_tables(result: AnalysisResult) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    summ = summary_dict(result)
    summ["feed_unit"] = FEED_UNITS[result.inputs["process"]]
    sld_df = pd.DataFrame({"spindle_speed_rpm": result.sld_rpm})
    for k, (bl, fc) in display_curves(result.sld_curves).items():
        sld_df[f"b_lim_mm [{k}]"] = bl * 1e3
        sld_df[f"f_chatter_Hz [{k}]"] = fc
    ts_df = pd.DataFrame({"t_s": result.sim.t, "x_m": result.sim.x, "v_m_s": result.sim.v,
                          "a_m_s2": result.sim.a})
    return summ, sld_df, ts_df


def build_export_zip(result: AnalysisResult, settings_dict: dict) -> bytes:
    """Return the bytes of chatter_results.zip."""
    summ, sld_df, ts_df = export_tables(result)
    summ["model_settings"] = settings_dict
    summ["values_requiring_verification"] = (MISSING + " for model settings marked "
                                             "'requires verification' in the sidebar")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("results_summary.json", json.dumps(summ, indent=2, default=float))
        z.writestr("sld.csv", sld_df.to_csv(index=False))
        z.writestr("time_response.csv", ts_df.to_csv(index=False))
    return buf.getvalue()
