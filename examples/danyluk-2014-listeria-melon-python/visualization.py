import numpy as np
import matplotlib.pyplot as plt

# Fig. 3 of Danyluk et al. (2014): contour plot of the predicted log CFU/g increase of
# L. monocytogenes on cut melons as a function of storage temperature and time.
temps = np.linspace(4, 25, 211)
t_max = max(15.0, 1.1 * storage_time)
days = np.linspace(0, t_max, 301)
TT, DD = np.meshgrid(temps, days)
Z = growth_rate_sqrt_model(TT) * DD * 24.0

fig, ax = plt.subplots(figsize=(10.5, 6.5))
cs = ax.contour(TT, DD, Z, levels=[0.5, 1, 2, 3, 4, 5, 6, 7, 8], colors="black", linewidths=0.9)
ax.clabel(cs, fmt="%g", fontsize=9)
ax.plot(temperature, storage_time, "o", color="crimson", ms=9, zorder=5)
ax.annotate("+%.2f log CFU/g" % log_increase, (temperature, storage_time), textcoords="offset points",
            xytext=(10, 8), color="crimson", fontsize=11, fontweight="bold")
ax.set_xlabel("Temperature (°C)")
ax.set_ylabel("Storage time (days)")
ax.set_xlim(4, 25)
ax.set_ylim(0, t_max)
ax.set_title("Predicted L. monocytogenes growth on cut melons (Danyluk et al. 2014, Fig. 3)\n"
             "contours: log CFU/g increase", fontsize=10)
# scenario box OUTSIDE the axes (right margin): it never hides curves or the marked point
fig.subplots_adjust(right=0.74)
fig.text(0.76, 0.5, "INPUT\n  T = %.1f \u00b0C\n  t = %.1f d\nOUTPUT\n  rate = %.4f\n    log CFU/g/h\n  increase = %.2f\n    log CFU/g"
         % (temperature, storage_time, growth_rate, log_increase),
         ha="left", va="center", fontsize=9, bbox=dict(boxstyle="round", fc="white", ec="grey"))
