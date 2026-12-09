## Thermal inactivation (D/z-concept) of food pathogens - van Asselt & Zwietering 2006

### Description
log D = log Dref - (T - Tref)/z (Eq. 2) with the global parameters of Table 1 of the paper (20 pathogen/product cases); log-linear inactivation: log reduction = t / D. The parameters are bundled as table1.csv (as printed in the paper) and are not editable.

### Reference
van Asselt ED, Zwietering MH (2006). Int. J. Food Microbiol. 107: 73-82. doi:10.1016/j.ijfoodmicro.2005.08.014

### Input parameters
organism (one of the 20 cases of Table 1, listed in the parameter description), prediction_level ('mean' or 'upper95', default upper95 = conservative), temperature in degC, time_min in min. Defaults: Listeria monocytogenes (various), 72 degC, 0.25 min (pasteurisation).

### Output
tref, z_value, log_dref (looked-up Table 1 values), d_value (min), log_reduction (log10). The visualization reproduces the paper's figures that Table 1 and Eqs. (1)-(2) can draw, one image file each: Fig. 1 log D vs. T for all pathogens, highlighting the chosen case and the scenario (fig01_all_pathogens_log_d.png, also the platform's plot.png); Fig. 2 and Fig. 3 the Salmonella and L. monocytogenes regression lines; Fig. 4 the paper's linear-inactivation example with and without lag phase (fixed numbers from its caption; the paper labels its time axis 'h' but its numbers are minutes); Fig. 6a/b log reduction of all pathogens for pasteurisation, sterilisation and UHT. Not reproduced: Fig. 5 and the data points of Figs. 2 and 3 (experimental D-values, not tabulated in the paper).

### Checks against the paper (section 3.3)
Pasteurisation (15 s, 72 degC), L. monocytogenes: mean 5.5 log (paper: 6), upper 95% 0.92 log (paper: 1). S. aureus, upper 95%: 1 min at 92 degC 148 log (paper: 152), 85 degC 23.7 log (paper: 24). Differences come from the rounding of the printed Table 1 values.
Note: the PDF text of Table 1 has lost all minus signs; the values in table1.csv were read from the page image.

### License
(c) 2005 Elsevier B.V. Table 1 values reproduced from the publication for scientific use.
