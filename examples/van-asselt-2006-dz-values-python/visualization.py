import numpy as np
import matplotlib.pyplot as plt

# van Asselt & Zwietering (2006): the figures the model can draw from Table 1 (table1.csv), Eq. (2) and Eq. (1).
# Figure inventory (SKILL.md, Rule 3):
#   Fig. 1  log D vs T, all pathogens                      -> fig01_*.png  MAIN figure: shows the scenario, drawn LAST and left open
#   Fig. 2  Salmonella spp.: regression lines              -> fig02_*.png  lines only: the paper's data points are not published
#   Fig. 3  L. monocytogenes: regression lines             -> fig03_*.png  lines only: the paper's data points are not published
#   Fig. 4  linear inactivation with/without lag (example) -> fig04_*.png  numbers printed in the caption, independent of the inputs
#   Fig. 5  D-values of Salmonella in beef                 -> NOT reproduced: experimental data, not tabulated in the paper
#   Fig. 6  log reduction by process, (a) mean (b) 95 %    -> fig06_*.png  both panels
# The figures are saved with the Figure method (fig.savefig): the platform deletes lines with plt.savefig(.
# The main figure stays open: the platform saves it as plot.png after this script.
CAP = 20.0                                   # Fig. 6 shows "> 20" at the top
_level_col = "log_dref_mean" if prediction_level == "mean" else "log_dref_pi95"
_level_txt = "mean" if prediction_level == "mean" else "95% upper"
_sel = _table[organism]
_micro = _sel["microorganism"]


def _logd(row, col, T):
    return log_d_eq2(T, float(row[col]), float(row["tref_C"]), float(row["z_C"]))


def _scenario_box(fig, right=0.72):
    """All INPUTs, the constants looked up in Table 1 and the results, OUTSIDE the axes."""
    fig.subplots_adjust(right=right)
    fig.text(right + 0.02, 0.5,
             "INPUT\n  organism:\n    %s\n  level: %s\n  T = %.1f °C\n  t = %.3g min\n"
             "Table 1 values used\n  Tref = %.0f °C\n  z = %.1f °C\n  log Dref = %.2f\n"
             "OUTPUT\n  D = %.4g min\n  log reduction = %.2f"
             % (organism, prediction_level, temperature, time_min, tref, z_value, log_dref, d_value, log_reduction),
             ha="left", va="center", fontsize=8.5, bbox=dict(boxstyle="round", fc="white", ec="grey"))


def _save(fig, name):
    fig.savefig(name, dpi=150, bbox_inches="tight")


def _mark_user_point(ax, dx=8, dy=8):
    ax.plot(temperature, np.log10(d_value), "o", color="crimson", mec="black", ms=11, zorder=6)
    ax.annotate("  log D = %.2f" % np.log10(d_value), (temperature, np.log10(d_value)), xytext=(dx, dy),
                textcoords="offset points", color="crimson", fontweight="bold")


def _line_figure(title, cases, labels, xlim, ylim, xticks, name):
    """Fig. 2 / Fig. 3: mean line (solid) and 95% upper line (dashed) of two cases: black = 'various', grey = special."""
    fig, ax = plt.subplots(figsize=(11.5, 6.8))
    T = np.arange(xlim[0], xlim[1] + 1, 1.0)
    for case, color, label in zip(cases, ("black", "0.6"), labels):
        row = _table[case]
        ax.plot(T, _logd(row, "log_dref_mean", T), color=color, lw=1.8, label="%s: regression (mean)" % label)
        ax.plot(T, _logd(row, "log_dref_pi95", T), color=color, lw=1.8, ls="--", label="%s: upper 95%% prediction level" % label)
    matched = _micro == _table[cases[0]]["microorganism"]      # does the selected organism belong to this figure?
    if matched:
        _mark_user_point(ax)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xticks(xticks)
    ax.grid(axis="y", color="0.7", lw=0.6)
    ax.set_xlabel("T (°C)")
    ax.set_ylabel("Log D (log min)")
    ax.set_title("%s - lines computed from Table 1 (Eq. 2)\nThe paper's experimental data points are not published "
                 "in tabular form and are not shown." % title, fontsize=10)
    ax.legend(loc="upper right", fontsize=8)
    if matched:                              # the scenario box only where the figure shows the scenario
        _scenario_box(fig)
    else:
        ax.text(0.01, 0.015, "selected organism (%s) is not part of this figure" % organism, transform=ax.transAxes,
                fontsize=8, color="0.35")
    _save(fig, name)
    plt.close(fig)                           # this figure only; the main figure below stays open


# ---- Fig. 2: Salmonella spp. ---------------------------------------------------------------------------------------
_line_figure("Fig. 2 - Salmonella spp.", ["Salmonella spp. (various)", "Salmonella spp. (chocolate)"],
             ["all other products", "chocolate"], (45, 95), (-3, 4), range(45, 96, 10), "fig02_salmonella_log_d.png")

# ---- Fig. 3: Listeria monocytogenes ------------------------------------------------------------------------------------
_line_figure("Fig. 3 - Listeria monocytogenes",
             ["Listeria monocytogenes (various)", "Listeria monocytogenes (salted 10%)"],
             ["all other products", "low aw (>10% NaCl or aw < 0.92)"], (45, 90), (-3, 3), range(45, 91, 10),
             "fig03_listeria_log_d.png")

# ---- Fig. 4: worked example of the paper (Salmonella in beef, Juneja & Eblen 2000) ---------------------------------------
# Numbers from the caption: lag 28.1 min, D = 1.61 min at 58 °C, average D (with lag, Eq. 1) = 7.23 min.
# N0 = 8 log cfu/ml is read from the paper's axis. The paper labels the time axis "h", but its curves
# only agree with its own caption values if the axis is in minutes: minutes are used here.
_t = np.linspace(0, 50, 501)
fig4, ax4 = plt.subplots(figsize=(9.5, 5.6))
ax4.plot(_t, 8 - _t / 1.61, color="black", ls=":", label="lag phase neglected (D = 1.61 min)")
ax4.plot(_t, np.where(_t < 28.1, 8.0, 8 - (_t - 28.1) / 1.61), color="black", lw=1.8, label="with lag phase (28.1 min)")
ax4.plot(_t, 8 - _t / 7.23, color="0.6", lw=1.8, label="lag included in D (average D = 7.23 min)")
ax4.set_xlim(0, 50)
ax4.set_ylim(-4, 10)
ax4.set_xlabel("time (min)  [labelled 'h' in the paper]")
ax4.set_ylabel("Log N (log cfu/ml)")
ax4.grid(axis="y", color="0.7", lw=0.6)
ax4.legend(loc="upper right", fontsize=8)
ax4.set_title("Fig. 4 - linear inactivation, log N = log N0 - t/D (paper's example, independent of the inputs)", fontsize=10)
_save(fig4, "fig04_inactivation_with_lag_example.png")
plt.close(fig4)

# ---- Fig. 6: log reduction for pasteurisation, sterilisation and UHT; (a) mean log Dref, (b) 95% upper level -------------
_processes = [("pasteurisation (15 s, 72 °C)", 72.0, 15.0 / 60.0, "^"),
              ("sterilisation (3 min, 120 °C)", 120.0, 3.0, "s"),
              ("UHT (2 s, 140 °C)", 140.0, 2.0 / 60.0, "D")]
fig6, axes6 = plt.subplots(2, 1, figsize=(14, 15))
for ax6, col, panel in zip(axes6, ("log_dref_mean", "log_dref_pi95"), ("a  mean log Dref", "b  95% upper prediction level")):
    vals = {c: [t / 10 ** _logd(r, col, T) for (_, T, t, _) in _processes] for c, r in _table.items()}
    order = sorted(vals, key=lambda c: tuple(-round(min(v, CAP), 2) for v in vals[c]))   # most easily inactivated first
    xs = list(range(len(order)))
    if col == _level_col:
        ax6.axvspan(order.index(organism) - 0.5, order.index(organism) + 0.5, color="#f4c542", alpha=0.25)
    for k, (label, _, _, marker) in enumerate(_processes):
        ax6.plot(xs, [min(vals[c][k], CAP) for c in order], color="black", lw=0.8, marker=marker, ms=5, label=label)
    if col == _level_col:
        ax6.plot([order.index(organism)], [min(log_reduction, CAP)], marker="*", ms=18, color="#d62728", mec="black",
                 ls="none", zorder=5, label="your scenario (T = %.4g °C, t = %.3g min)" % (temperature, time_min))
    ax6.set_xlim(-0.6, len(order) - 0.4)
    ax6.set_ylim(0, CAP)
    ax6.set_yticks(range(0, 21, 2))
    ax6.set_yticklabels([str(v) for v in range(0, 20, 2)] + ["> 20"])
    ax6.set_ylabel("Log reduction")
    ax6.set_xticks(xs)
    ax6.set_xticklabels(order, rotation=90, fontsize=8)
    ax6.tick_params(axis="x", pad=2)
    ax6.grid(axis="x", color="0.6", lw=0.6)
    ax6.set_title("Fig. 6%s" % panel, loc="left", fontsize=11)
axes6[0].legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8, framealpha=0.9)   # outside the axes
fig6.subplots_adjust(right=0.80, hspace=0.9, bottom=0.14, top=0.97)
_scenario_box(fig6, right=0.80)
_save(fig6, "fig06_log_reduction_by_process.png")
plt.close(fig6)

# ---- Fig. 1 (MAIN figure, drawn last, left open: the platform saves it as plot.png) ---------------------------------------
fig1, ax = plt.subplots(figsize=(11.5, 7))
T = np.arange(50, 131, 1.0)
for name, row in _table.items():
    y = _logd(row, _level_col, T)
    chosen = name == organism
    ax.plot(T, y, color="crimson" if chosen else "0.55", lw=2.6 if chosen else 0.9, zorder=3 if chosen else 2)
    ax.plot(T[::5], y[::5], marker="o", ms=3, ls="none", color="crimson" if chosen else "0.55")
_mark_user_point(ax)
ax.set_xlim(50, 130)
ax.set_ylim(-5, 5)
ax.set_xlabel("T (°C)")
ax.set_ylabel("Log D (log min)")
ax.set_title("Fig. 1 - Heat resistance of all pathogens (paper: 95%% upper prediction level; shown: %s level)\n"
             "selected: %s" % (_level_txt, organism), fontsize=10)
_scenario_box(fig1, right=0.70)
_save(fig1, "fig01_all_pathogens_log_d.png")
