# Runs the authors' own globorisk R code over an India grid: Rscript --vanilla tools/globorisk_reference_grid.R <clone> <out.csv>
# Output committed as tests/cardio/globorisk_india_grid.csv (R 4.3.3, package commit ea833709).
a <- commandArgs(TRUE); load(file.path(a[1],"R/sysdata.rda")); source(file.path(a[1],"R/globorisk.R"))
g <- expand.grid(sex=0:1, age=c(40,44,45,52,59,60,67,74,75,79,80), sbp=c(100,128,151,190), smk=0:1, x=1:3)
g$tc <- c(3.6,4.9,7.1)[g$x]; g$dm <- c(0,1,0)[g$x]; g$bmi <- c(18.2,24.6,33.3)[g$x]
g$lab <- suppressWarnings(globorisk(g$sex,g$age,g$sbp,tc=g$tc,dm=g$dm,smk=g$smk,iso="IND",year=2020,version="lab"))
g$office <- suppressWarnings(globorisk(g$sex,g$age,g$sbp,smk=g$smk,bmi=g$bmi,iso="IND",year=2020,version="office"))
g$x <- NULL; write.csv(format(g,digits=15,trim=TRUE,scientific=FALSE), a[2], row.names=FALSE, quote=FALSE)
