# code-v4infra4 Y3: print the numbers held in an .rds / .RData / .rda file as text so the existing numeric comparison
# and the paper-number match can see them. Objects in sorted name order; lists/data frames/S4 slots walked recursively
# in their own order; numeric values only (logicals, characters and factors skipped); 7 significant digits.
# EG v4i4 conditions (fixed before dev validation): integer-valued numbers are dropped (sample sizes, seeds, years,
# counts, codes carried over from inputs); data frames / matrices with more than 1000 rows and numeric vectors longer
# than 10000 are skipped (saved copies of data, simulation draws); a file whose kept numbers exceed 200000 is not
# compared at all (prints LOAD-ERROR truncated) rather than compared on a prefix.
args <- commandArgs(trailingOnly = TRUE)
f <- args[1]
env <- new.env()
objs <- tryCatch({
  if (grepl("\\.rds$", f, ignore.case = TRUE)) list(obj = readRDS(f))
  else { nm <- load(f, envir = env); mget(sort(nm), envir = env) }
}, error = function(e) { cat("LOAD-ERROR\n"); quit(status = 0) })
out <- list(); n <- 0L
walk <- function(x, depth = 0) {
  if (depth > 30) return(invisible())
  if ((is.data.frame(x) || is.matrix(x)) && NROW(x) > 1000) return(invisible())
  if (is.numeric(x) && !is.factor(x)) {
    if (length(x) > 10000) return(invisible())
    v <- as.vector(x); v <- v[is.finite(v)]; v <- v[v != round(v)]
    if (length(v)) {
      n <<- n + length(v)
      if (n > 200000L) { cat("LOAD-ERROR truncated\n"); quit(status = 0) }
      out[[length(out) + 1]] <<- formatC(v, digits = 7, format = "g")
    }
  } else if (is.list(x)) {
    for (el in x) walk(el, depth + 1)
  } else if (isS4(x)) {
    for (s in methods::slotNames(x)) walk(methods::slot(x, s), depth + 1)
  }
}
for (o in objs) walk(o)
cat(unlist(out), sep = "\n")
