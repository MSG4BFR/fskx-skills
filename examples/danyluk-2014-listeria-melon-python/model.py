# Danyluk MD, Friedrich LM, Schaffner DW (2014). Modeling the growth of Listeria monocytogenes on
# cut cantaloupe, honeydew and watermelon. Food Microbiology 38: 52-55. doi:10.1016/j.fm.2013.08.001
#
# Square-root (Ratkowsky) model for the growth rate, section 3:
#   sqrt(growth rate) = b * (T - T0),  T0 = -0.5108 degC   (equivalently 0.0186*(T + 0.5108))
# No lag time (fail-safe assumption of the paper): log CFU/g increase = growth rate * time.
#
# All parameters are injected at runtime by the FSKX tool from sim.sedml.
# INPUT:    temperature, storage_time
# CONSTANT: b, T0
# OUTPUT:   growth_rate (log CFU/g/h), log_increase (log CFU/g)

if not (4.0 <= temperature <= 25.0):
    raise ValueError("temperature = %s degC is outside the range of the experiments (4-25 degC)." % temperature)
if storage_time < 0:
    raise ValueError("storage_time must be >= 0 days")


def growth_rate_sqrt_model(T):
    """Growth rate in log CFU/g per hour (square-root model, section 3)."""
    return (b * (T - T0)) ** 2


growth_rate = growth_rate_sqrt_model(temperature)
log_increase = growth_rate * storage_time * 24.0   # storage_time in days, rate per hour
print("T = %.1f degC, %.1f d -> growth rate %.4f log CFU/g/h, increase %.2f log CFU/g"
      % (temperature, storage_time, growth_rate, log_increase))
