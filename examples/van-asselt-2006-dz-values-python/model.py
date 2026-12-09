# van Asselt ED, Zwietering MH (2006). A systematic approach to determine global thermal
# inactivation parameters for various food pathogens. Int. J. Food Microbiology 107: 73-82.
# doi:10.1016/j.ijfoodmicro.2005.08.014
#
# D/z-concept, Eq. (2):   log D = log Dref - (T - Tref) / z        (D in min)
# Log-linear inactivation (Fig. 4):  log N = log N0 - t / D   ->   log reduction = t / D
# The published parameters (Table 1) are NOT inputs: they are read from the bundled table
# table1.csv, exactly as printed in the paper.
#
# All parameters are injected at runtime by the FSKX tool from sim.sedml.
# INPUT:    organism, prediction_level, temperature, time_min
# CONSTANT: table_file
# OUTPUT:   tref, z_value, log_dref, d_value, log_reduction
import csv

with open(table_file, newline="", encoding="utf-8") as _fh:
    _table = {_row["case"]: _row for _row in csv.DictReader(_fh)}

if organism not in _table:
    raise ValueError("Unknown organism/case %r. Available: %s" % (organism, "; ".join(_table)))
if prediction_level not in ("mean", "upper95"):
    raise ValueError("prediction_level must be 'mean' or 'upper95', not %r" % prediction_level)
if time_min < 0:
    raise ValueError("time_min must be >= 0")
if not 40.0 <= temperature <= 140.0:
    print("WARNING: %.1f degC is outside the 40-140 degC range covered by the paper (Fig. 1, section 3.3)" % temperature)

_case = _table[organism]
tref = float(_case["tref_C"])
z_value = float(_case["z_C"])
log_dref = float(_case["log_dref_mean"] if prediction_level == "mean" else _case["log_dref_pi95"])


def log_d_eq2(T, log_dref_, tref_, z_):
    """Eq. (2): log10 of the D-value (min) at temperature T."""
    return log_dref_ - (T - tref_) / z_


d_value = 10.0 ** log_d_eq2(temperature, log_dref, tref, z_value)      # min
log_reduction = time_min / d_value                                      # log10 reduction (Fig. 4)
print("%s, %s: T=%.1f degC, t=%.3g min -> D=%.4g min, log reduction = %.2f"
      % (organism, prediction_level, temperature, time_min, d_value, log_reduction))
