df <- read.csv("data/data.csv")
sub <- df[df$x >= 2, ]
m <- lm(y ~ x, data=sub)
s <- summary(m)$coefficients
dir.create("results", showWarnings=FALSE)
con <- file("results/table.txt", "w")
writeLines("term estimate se", con)
for (i in seq_len(nrow(s))) {
  writeLines(sprintf("%s %.6f %.6f", rownames(s)[i], s[i, 1], s[i, 2]), con)
}
writeLines(sprintf("n %d", length(residuals(m))), con)
writeLines(sprintf("r2 %.6f", summary(m)$r.squared), con)
close(con)
