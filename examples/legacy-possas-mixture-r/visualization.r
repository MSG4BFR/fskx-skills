#######################################
# Visulisation skript
#######################################
library(gridBase)
library(gridExtra)
library(grid)


# prevalence as a table
myTable <-  as.data.frame(paste(p1*100,'%'))
rownames(myTable) <- 'Prevalence in the\nmixture tank'
colnames(myTable) <- 'p1'
mytheme <- gridExtra::ttheme_default(
  core = list(fg_params=list(cex = 1.0)),
  colhead = list(fg_params=list(cex = 1.0)),
  rowhead = list(fg_params=list(cex = 0.95)))
myTable <- gridExtra::tableGrob(myTable, theme = mytheme)


# bringing all results into 1 frame
par(mfrow=c(2,2))
hist(Nmix, 
     main='Total microbial load\nin the mixture',
     xlab='Nmix [cfu/mixture]')
hist(NmixG,
     main='Microbial concentration\nin the mixture',
     xlab='Nmix [cfu/g]')
hist(log(NmixG),
     main='Microbial concentration\nin the mixture',
     xlab='Nmix [log cfu/g]')
plot.new()
vps <- baseViewports()
pushViewport(vps$figure)
vp1 <-plotViewport()
grid.draw(myTable)
