## L. monocytogenes growth on cut melons (Danyluk et al. 2014)

### Description
Square-root (Ratkowsky) model: sqrt(growth rate) = 0.0186*(T + 0.5108), growth rate in log CFU/g/h. No lag phase (fail-safe, as in the paper). Increase = rate * time.

### Reference
Danyluk MD, Friedrich LM, Schaffner DW (2014). Food Microbiology 38: 52-55. doi:10.1016/j.fm.2013.08.001

### Input parameters
temperature (4-25 degC, default 5), storage_time in days (>= 0, default 15). Outside 4-25 degC an error is raised.

### Output
growth_rate (log CFU/g/h), log_increase (log CFU/g). The plot reproduces Fig. 3 (contour plot of the log increase vs. temperature and time).

### Checks against the paper
5 degC, 15 d -> 3.78 log CFU/g (paper: ca. 4); 4 degC, 6 d -> 1.01 log CFU/g (paper: ca. 1). In the extracted PDF text the equation reads (T - 0.5108); the paper states T0 is negative, i.e. (T + 0.5108).

### License
(c) 2013 Elsevier Ltd. Equation reproduced from the publication for scientific use.
