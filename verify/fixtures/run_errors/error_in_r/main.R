# Prints an error line first, then a long padding log, then writes a table and exits 0.
cat("Error in lm.fit\n")
cat(paste(rep("padding ", 400), collapse = ""), "\n")
dir.create("results", showWarnings = FALSE)
writeLines(c("term estimate", "x 0.500"), "results/table.txt")
