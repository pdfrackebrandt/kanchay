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

local({
  .e <- base::getOption("verify.compat.env")
  if (is.null(.e) || isTRUE(.e$.v3)) return(invisible())
  .e$.v3 <- TRUE
  .holder <- base::new.env(parent = base::baseenv())
  .holder$.verify_env <- .e
  for (.n in base::ls(.e, all.names = TRUE)) {
    .f <- base::get(.n, envir = .e)
    if (is.function(.f) && identical(base::environment(.f), base::globalenv())) {
      base::environment(.f) <- .holder
      base::assign(.n, .f, envir = .e)
    }
  }
  .e$.pkgroot <- base::Sys.getenv("VERIFY_PKG_ROOT", "")
  .e$.index <- NULL
  .v2resolve <- .e$.resolve
  .e$.find <- function(p) {
    root <- .e$.pkgroot
    if (!nzchar(root) || !base::dir.exists(root)) return(NA_character_)
    if (is.null(.e$.index)) {
      fs <- base::list.files(root, recursive = TRUE, all.files = FALSE, include.dirs = TRUE)
      .e$.index <- base::gsub("\\\\", "/", fs)
    }
    parts <- base::strsplit(base::gsub("\\\\", "/", p), "/", fixed = TRUE)[[1]]
    parts <- parts[nzchar(parts) & parts != "." & parts != ".." & !base::grepl(":$", parts)]
    if (!length(parts)) return(NA_character_)
    for (k in base::seq_along(parts)) {
      tail <- base::paste(parts[k:length(parts)], collapse = "/")
      hit <- .e$.index[.e$.index == tail | base::endsWith(.e$.index, paste0("/", tail))]
      if (length(hit) == 1) return(base::file.path(root, hit))
      if (length(hit) > 1) return(NA_character_)
    }
    NA_character_
  }
  .e$.resolve <- function(path) {
    r <- .v2resolve(path)
    p <- base::as.character(path)[1]
    if (!identical(r, path) || !is.character(p) || is.na(p) || !nzchar(p) || base::file.exists(p)) return(r)
    if (base::grepl("^(https?|ftp)://", p)) return(path)
    h <- .e$.find(p)
    if (!is.na(h)) return(h)
    path
  }
  .e$.resolve_out <- function(path) {
    p <- base::as.character(path)[1]
    if (!is.character(p) || is.na(p) || !nzchar(p) || base::grepl("^(https?|ftp)://", p)) return(path)
    d <- base::dirname(p)
    if (base::dir.exists(d)) return(path)
    h <- .e$.find(d)
    if (!is.na(h) && base::dir.exists(h)) return(base::file.path(h, base::basename(p)))
    path
  }
  for (fn in c("file", "gzfile", "bzfile", "xzfile")) {
    orig <- base::get(fn, envir = base::baseenv())
    w <- local({ o <- orig; function(description = "", open = "", ...) {
      if (is.character(description) && length(description) == 1 && nzchar(description) &&
          !base::grepl("^(stdin|clipboard)", description)) {
        description <- if (nzchar(open) && base::grepl("^[wa]", open)) .e$.resolve_out(description) else .e$.resolve(description)
      }
      o(description, open, ...) } })
    base::environment(w) <- base::list2env(list(o = orig, .e = .e), parent = base::baseenv())
    try({ base::unlockBinding(fn, base::baseenv()); base::assign(fn, w, envir = base::baseenv()); base::lockBinding(fn, base::baseenv()) }, silent = TRUE)
  }
  hooks <- list(data.table = "fread", readr = c("read_csv", "read_csv2", "read_delim", "read_tsv", "read_rds", "read_lines"),
                haven = c("read_dta", "read_sav", "read_sas"), readxl = c("read_excel", "read_xlsx", "read_xls", "excel_sheets"),
                R.matlab = "readMat", openxlsx = c("read.xlsx", "loadWorkbook"), arrow = c("read_parquet", "read_feather"),
                foreign = c("read.dta", "read.spss"), vroom = "vroom", fst = "read_fst", qs = "qread", rio = "import",
                sf = "st_read", jsonlite = "fromJSON")
  for (pkg in names(hooks)) local({
    fns <- hooks[[pkg]]; pk <- pkg
    base::setHook(base::packageEvent(pk, "onLoad"), function(...) {
      ns <- base::asNamespace(pk)
      for (fn in fns) if (base::exists(fn, envir = ns, inherits = FALSE)) {
        f <- base::get(fn, envir = ns)
        if (is.function(f) && length(base::formals(f))) {
          g <- local({ o <- f; function(...) {
            a <- base::list(...)
            if (length(a) && is.character(a[[1]]) && length(a[[1]]) == 1) a[[1]] <- .e$.resolve(a[[1]])
            base::do.call(o, a) } })
          try(utils::assignInNamespace(fn, g, pk), silent = TRUE)
        }
      }
    })
  })
  pre <- base::Sys.getenv("VERIFY_PRELOAD", "")
  if (nzchar(pre) && base::file.exists(pre) && nzchar(.e$.script)) {
    rows <- base::readLines(pre, warn = FALSE)
    for (row in rows) {
      kv <- base::strsplit(row, "\t", fixed = TRUE)[[1]]
      if (length(kv) == 2 && identical(base::normalizePath(kv[1], mustWork = FALSE), .e$.script)) {
        pk <- base::strsplit(kv[2], ",", fixed = TRUE)[[1]]
        pk <- pk[base::vapply(pk, function(p) nzchar(base::system.file(package = p)), logical(1))]
        if (length(pk)) base::options(defaultPackages = base::unique(c(base::getOption("defaultPackages"), pk)))
      }
    }
  }
})
