# Rubio et al. (2018) Food Microbiology 69:18-24, Equation (3): HHP inactivation of
# L. monocytogenes in chorizo.  Parameters are injected from sim.sedml - do NOT declare them here.
# INPUT: aw, P, t      CONSTANT: b0, b_aw, b_aw2, b_P, b_P2, b_t, b_t2, b_Pt
# OUTPUT: logred (log10 N/N0, negative = inactivation), cycles (= -logred)

limits <- list(aw = c(0.79, 0.92), P = c(349, 600), t = c(0, 12.53))
scenario <- list(aw = aw, P = P, t = t)
for (nm in names(limits)) {
  if (scenario[[nm]] < limits[[nm]][1] || scenario[[nm]] > limits[[nm]][2]) {
    stop(sprintf("%s = %s is outside the fitted range (%s to %s). Allowed: aw 0.79-0.92, P 349-600 MPa, t 0-12.53 min.",
                 nm, scenario[[nm]], limits[[nm]][1], limits[[nm]][2]))
  }
}

logred_eq3 <- function(aw, P, t) {
  b0 + b_aw * aw + b_aw2 * aw^2 + b_P * P + b_P2 * P^2 + b_t * t + b_t2 * t^2 + b_Pt * P * t
}

logred <- logred_eq3(aw, P, t)
cycles <- -logred
cat(sprintf("aw = %.2f, P = %.0f MPa, t = %.2f min -> log(N/N0) = %.2f log cfu/g\n", aw, P, t, logred))
