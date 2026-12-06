# Compatibility: ignore setwd() to a path that does not exist in the sandbox
# (author-machine working directories). Lives in an attached environment so
# it survives rm(list = ls(all = TRUE)), which replication scripts often run
# before setwd().
if (!"rivendell:setwd" %in% search()) {
  .rivendell_env <- new.env(parent = baseenv())
  .rivendell_env$setwd <- function(dir) {
    target <- tryCatch(base::path.expand(as.character(dir)[1]), error = function(e) as.character(dir)[1])
    if (is.character(target) && nzchar(target) && base::dir.exists(target)) {
      base::setwd(target)
    } else {
      invisible(base::setwd(base::getwd()))
    }
  }
  base::attach(.rivendell_env, name = "rivendell:setwd", warn.conflicts = FALSE)
}
