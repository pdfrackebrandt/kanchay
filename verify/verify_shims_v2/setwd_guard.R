if (!"verify:compat" %in% search()) {
  .verify_env <- new.env(parent = baseenv())
  .verify_env$.root <- base::getwd()
  .verify_env$.script <- local({
    a <- base::commandArgs(trailingOnly = FALSE)
    f <- base::sub("^--file=", "", a[base::grepl("^--file=", a)])
    if (length(f)) base::normalizePath(f[1], mustWork = FALSE) else ""
  })
  .verify_env$.resolve <- function(path) {
    p <- base::as.character(path)[1]
    if (!is.character(p) || is.na(p) || !nzchar(p) || base::file.exists(p)) return(path)
    parts <- base::strsplit(base::gsub("\\\\", "/", p), "/", fixed = TRUE)[[1]]
    parts <- parts[nzchar(parts) & parts != "." & parts != ".."]
    roots <- base::unique(c(base::getwd(), base::dirname(.verify_env$.script), .verify_env$.root))
    for (k in base::seq_along(parts)) {
      tail <- base::paste(parts[k:length(parts)], collapse = "/")
      for (r in roots) {
        for (up in c(r, base::dirname(r), base::dirname(base::dirname(r)))) {
          cand <- base::file.path(up, tail)
          if (base::file.exists(cand)) return(cand)
        }
      }
      if (k == length(parts)) break
    }
    path
  }
  .verify_env$source <- function(file, ...) base::source(.verify_env$.resolve(file), ...)
  .verify_env$sys.source <- function(file, ...) base::sys.source(.verify_env$.resolve(file), ...)
  .verify_env$setwd <- function(dir) {
    target <- tryCatch(base::path.expand(as.character(dir)[1]), error = function(e) as.character(dir)[1])
    if (is.character(target) && nzchar(target) && base::dir.exists(target)) {
      base::setwd(target)
    } else {
      r <- .verify_env$.resolve(target)
      if (is.character(r) && base::dir.exists(r)) base::setwd(r) else invisible(base::setwd(base::getwd()))
    }
  }
  .verify_env$install.packages <- function(pkgs, ...) {
    missing <- pkgs[!base::vapply(pkgs, function(p) base::nzchar(base::system.file(package = p)), logical(1))]
    if (length(missing)) base::message("verify: not installed in the sandbox (no network): ", base::paste(missing, collapse = ", "))
    invisible(NULL)
  }
  base::attach(.verify_env, name = "verify:compat", warn.conflicts = FALSE)
  base::options(verify.compat.env = .verify_env)
  base::setHook(base::packageEvent("utils", "attach"), function(...) {
    e <- base::getOption("verify.compat.env")
    if ("verify:compat" %in% base::search()) base::detach("verify:compat", character.only = TRUE)
    base::attach(e, name = "verify:compat", warn.conflicts = FALSE)
  })
  base::setHook(base::packageEvent("rstudioapi", "onLoad"), function(...) {
    ctx <- function(...) list(id = "", path = .verify_env$.script, contents = character(), selection = list())
    for (fn in c("getActiveDocumentContext", "getSourceEditorContext")) {
      try(utils::assignInNamespace(fn, ctx, "rstudioapi"), silent = TRUE)
    }
    try(utils::assignInNamespace("isAvailable", function(...) TRUE, "rstudioapi"), silent = TRUE)
    try(utils::assignInNamespace("verifyAvailable", function(...) invisible(TRUE), "rstudioapi"), silent = TRUE)
  })
}
