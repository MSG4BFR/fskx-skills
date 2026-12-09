# Parameters (iter, NPMmean, NPMsd, percPMmin, percPMmax, Wbatch, prevTarget) are injected by the FSKX tool (sim.sedml)
#######################################
# Model skript
#######################################
#creating distribution from given parameters
NPMdist <- rnorm(iter,NPMmean,NPMsd)
percPMdist <- runif(iter,percPMmin,percPMmax)

# MC sim for microbial load
Nmix <- 10^NPMdist*percPMdist/100*Wbatch*1000

# unit changes to cfu/g
NmixG <- Nmix/(Wbatch*1000)

# prevalence calculations
NmixCum <- ecdf(Nmix)
p1 <- 1- NmixCum(prevTarget)
