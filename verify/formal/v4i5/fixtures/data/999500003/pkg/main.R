library(SDMTools)
m <- matrix(c(1,1,0,0,1,1,0,0,1), 3)
cs <- ClassStat(m, cellsize = 1)
write.csv(round(cs[, c("class", "n.patches", "total.area")], 3), "res.csv", row.names = FALSE)
