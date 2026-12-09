# Fig. 3 of Rubio et al. (2018): contour of log(N/N0) over time and pressure at the chosen aw
tg <- seq(0, 14, length.out = 141)
pg <- seq(350, 600, length.out = 126)
z <- outer(tg, pg, function(tt, pp) logred_eq3(aw, pp, tt))
contour(tg, pg, z, levels = -7:1, xlab = "Time (min)", ylab = "Pressure (MPa)", xlim = c(0, 14), ylim = c(350, 600),
        main = sprintf("HHP inactivation of L. monocytogenes in chorizo (Rubio et al. 2018, Fig. 3)\nlog(N/N0), aw = %.2f", aw),
        cex.main = 0.8)
abline(v = limits$t[2], lty = 2, col = "grey")
points(t, P, pch = 19, col = "red", cex = 1.6)
text(t, P, sprintf("%.2f log cfu/g", logred), pos = 2, col = "red", font = 2)
legend("bottomright", bty = "o", cex = 0.8,
       legend = c("INPUT", sprintf("aw = %.2f", aw), sprintf("P = %.0f MPa", P), sprintf("t = %.2f min", t),
                  "OUTPUT", sprintf("log(N/N0) = %.2f", logred)))
