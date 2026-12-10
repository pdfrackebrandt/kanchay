library(units)
x <- set_units(c(1.5, 2.5, 3.25), m)
y <- set_units(x, cm)
cat(sprintf("%.3f\n", as.numeric(y)), file = "res.txt")
