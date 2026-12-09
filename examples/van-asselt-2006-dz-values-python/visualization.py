import numpy as np
import matplotlib.pyplot as plt

# Fig. 1 of van Asselt & Zwietering (2006): log D against temperature for all pathogens,
# using the 95% upper prediction level (here: the level chosen by the user).
level_col = "log_dref_mean" if prediction_level == "mean" else "log_dref_pi95"
T = np.arange(50, 131, 1.0)
fig, ax = plt.subplots(figsize=(11.5, 7))
for name, row in _table.items():
    y = log_d_eq2(T, float(row[level_col]), float(row["tref_C"]), float(row["z_C"]))
    chosen = name == organism
    ax.plot(T, y, color="crimson" if chosen else "0.55", lw=2.6 if chosen else 0.9, zorder=3 if chosen else 2)
    ax.plot(T[::5], y[::5], marker="o", ms=3, ls="none", color="crimson" if chosen else "0.55")
ax.plot(temperature, np.log10(d_value), "o", color="crimson", mec="black", ms=11, zorder=5)
ax.annotate("  log D = %.2f" % np.log10(d_value), (temperature, np.log10(d_value)), xytext=(8, 8),
            textcoords="offset points", color="crimson", fontweight="bold")
ax.set_xlim(50, 130)
ax.set_ylim(-5, 5)
ax.set_xlabel("T (°C)")
ax.set_ylabel("Log D (log min)")
ax.set_title("Heat resistance of all pathogens (95%% prediction upper level per paper; shown: %s level)\n"
             "van Asselt & Zwietering 2006, Fig. 1 - selected: %s" % (
                 "mean" if prediction_level == "mean" else "95% upper", organism), fontsize=10)
fig.subplots_adjust(right=0.70)
fig.text(0.72, 0.5,
         "INPUT\n  organism:\n    %s\n  level: %s\n  T = %.1f °C\n  t = %.3g min\n"
         "Table 1 values used\n  Tref = %.0f °C\n  z = %.1f °C\n  log Dref = %.2f\n"
         "OUTPUT\n  D = %.4g min\n  log reduction = %.2f"
         % (organism, prediction_level, temperature, time_min, tref, z_value, log_dref, d_value, log_reduction),
         ha="left", va="center", fontsize=8.5, bbox=dict(boxstyle="round", fc="white", ec="grey"))
