## L. monocytogenes inactivation by HHP in Spanish chorizo (Rubio et al. 2018)

### Description
Polynomial response-surface model (Eq. 3 of the paper) for the log reduction of Listeria monocytogenes in chorizo sausage after high hydrostatic pressure treatment.

### Reference
Rubio B, Possas A, Rincon F, Garcia-Gimeno RM, Martinez B (2018). Food Microbiology 69: 18-24. doi:10.1016/j.fm.2017.07.012

### Input parameters
water_activity (0.79-0.92, default 0.86), pressure in MPa (349-600, default 550), hold_time in min (0-12.53, default 12.3). Values outside these ranges raise an error: the model is valid only inside the experimental design.

### Output
log_reduction = log10(N/N0) in log cfu/g (negative = inactivation); log_cycles_inactivated = -log_reduction.
The plot reproduces Fig. 3 (contour plot of log(N/N0) vs. time and pressure) for the chosen aw and marks the chosen scenario.

### Checks against the paper
The eight coefficients are CONSTANTs (they are the published model). The printed coefficients are rounded (e.g. 0.00007 for the P^2 term, which is multiplied by up to 360000), so results deviate slightly from numbers quoted in the text: at aw 0.86, 550 MPa, 10 min the code gives -2.24 log cfu/g, the text of section 3.3 quotes 3.76 log cfu/g; Fig. 3 (contour -2 / -3) is consistent with the code value.

### License
(c) 2017 Elsevier Ltd. The model equation and its coefficients are reproduced from the publication for scientific use.
