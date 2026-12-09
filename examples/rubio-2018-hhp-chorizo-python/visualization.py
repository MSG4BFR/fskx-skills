import numpy as np
import matplotlib.pyplot as plt

# Reproduces Fig. 3 of Rubio et al. (2018): contour plot of log(N/N0) as a function of pressure
# and holding time, for the selected water activity (the paper shows aw = 0.86).
t_grid = np.linspace(0.0, 14.0, 281)          # axes as published: 0-14 min, 350-600 MPa
p_grid = np.linspace(350.0, 600.0, 251)
T, P = np.meshgrid(t_grid, p_grid)
Z = log_reduction_eq3(water_activity, P, T)

fig, ax = plt.subplots(figsize=(10.5, 7))
cs = ax.contour(T, P, Z, levels=np.arange(-7, 2), colors="black", linewidths=0.9)
ax.clabel(cs, fmt="%d", fontsize=10)
ax.axvline(_design_range["hold_time"][1], color="grey", ls="--", lw=0.8)
ax.text(_design_range["hold_time"][1] + 0.1, 598, "beyond tested\nholding time", fontsize=8,
        color="grey", va="top")
ax.plot(hold_time, pressure, "o", color="crimson", ms=9, zorder=5)
ax.annotate("%.2f log cfu/g" % log_reduction, (hold_time, pressure), textcoords="offset points",
            xytext=(-120, 12), color="crimson", fontsize=11, fontweight="bold")
ax.set_xlim(0, 14)
ax.set_ylim(350, 600)
ax.set_xlabel("Time (min)")
ax.set_ylabel("Pressure (MPa)")
ax.set_title("HHP inactivation of L. monocytogenes in chorizo (Rubio et al. 2018, Fig. 3)\n"
             "log(N/N0) in log cfu/g, contour plot at a$_w$ = %.2f" % water_activity, fontsize=10)
# scenario box OUTSIDE the axes (right margin): it never hides curves or the marked point
fig.subplots_adjust(right=0.78, top=0.9)
fig.text(0.80, 0.5, "INPUT\n  a$_w$ = %.2f\n  P = %.0f MPa\n  t = %.2f min\nOUTPUT\n  log(N/N0) = %.2f\n    log cfu/g"
         % (water_activity, pressure, hold_time, log_reduction),
         ha="left", va="center", fontsize=9, bbox=dict(boxstyle="round", fc="white", ec="grey"))
