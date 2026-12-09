# Rubio B, Possas A, Rincon F, Garcia-Gimeno RM, Martinez B (2018). Model for Listeria
# monocytogenes inactivation by high hydrostatic pressure processing in Spanish chorizo
# sausage. Food Microbiology 69: 18-24.  doi:10.1016/j.fm.2017.07.012
#
# Second-order polynomial response-surface model, Equation (3):
#   log(N/N0) = b0 + b_aw*aw + b_aw2*aw^2 + b_P*P + b_P2*P^2 + b_t*t + b_t2*t^2 + b_Pt*P*t
#
# All parameters are injected at runtime by the FSKX tool from sim.sedml.
# Do NOT declare any parameter values here.
#
# Expected variables in scope (INPUT):
#   water_activity, pressure, hold_time
# Expected variables in scope (CONSTANT, Eq. 3 coefficients):
#   b0, b_aw, b_aw2, b_P, b_P2, b_t, b_t2, b_Pt
# Results (OUTPUT):
#   log_reduction  - log10(N/N0) in log cfu/g (negative = inactivation, as in Eq. 3 and Fig. 3)
#   log_cycles_inactivated - the same as a positive number of log cycles (-log_reduction)

# The model is valid only inside the central composite design of the study (Table 1; section 3.4).
_design_range = {
    "water_activity": (0.79, 0.92),
    "pressure": (349.0, 600.0),
    "hold_time": (0.0, 12.53),
}
_scenario = {"water_activity": water_activity, "pressure": pressure, "hold_time": hold_time}
for _name, (_lo, _hi) in _design_range.items():
    if not (_lo <= _scenario[_name] <= _hi):
        raise ValueError(
            "%s = %s is outside the range the model was fitted for (%s to %s). "
            "Allowed: aw 0.79-0.92, pressure 349-600 MPa, hold time 0-12.53 min."
            % (_name, _scenario[_name], _lo, _hi))


def log_reduction_eq3(aw, P, t):
    """Equation (3): log(N/N0) of L. monocytogenes after HHP in chorizo (log cfu/g)."""
    return (b0 + b_aw * aw + b_aw2 * aw ** 2
            + b_P * P + b_P2 * P ** 2
            + b_t * t + b_t2 * t ** 2
            + b_Pt * P * t)


log_reduction = log_reduction_eq3(water_activity, pressure, hold_time)
log_cycles_inactivated = -log_reduction
print("aw = %.2f, P = %.0f MPa, t = %.2f min -> log(N/N0) = %.2f log cfu/g"
      % (water_activity, pressure, hold_time, log_reduction))
