df <- read.csv("data/data.csv")
m <- fixest::feols(y ~ x | id, data=df)
s <- as.data.frame(summary(m)$coeftable)
dir.create("results", showWarnings=FALSE)
con <- file("results/table.txt", "w")
writeLines("term estimate se", con)
for (i in seq_len(nrow(s))) {
  writeLines(sprintf("%s %.6f %.6f", rownames(s)[i], s[i, 1], s[i, 2]), con)
}
writeLines(sprintf("n %d", m$nobs), con)
close(con)
