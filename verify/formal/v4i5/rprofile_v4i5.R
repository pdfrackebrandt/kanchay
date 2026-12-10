
# code-v4infra5 Z3: non-interactive default graphics device keeps a display list, so dev.copy2pdf / dev.print /
# dev.copy2eps work as they do in an interactive session (they refuse to copy from a device without one).
# Z4: the "directory of this script" idiom sys.frame(1)$ofile, which only works under source(), returns the script
# file given to Rscript when the stack has no such frame (top level of an Rscript run).
local({
  options(device = function(...) {
    grDevices::pdf(...)
    try(grDevices::dev.control(displaylist = "enable"), silent = TRUE)
    invisible(NULL)
  })
  a <- commandArgs(FALSE)
  fa <- sub("^--file=", "", a[grepl("^--file=", a)])
  txt <- if (length(fa) == 1 && file.exists(fa)) tryCatch(readLines(fa, warn = FALSE), error = function(e) "") else ""
  if (any(grepl("sys\\.frame\\(\\s*1\\s*\\)\\$ofile", txt))) {
    ns <- baseenv()
    f0 <- get("sys.frame", envir = ns)
    sf <- function(which = 0) {
      pf <- parent.frame()
      fr <- sys.frames(); fr <- fr[-length(fr)]
      cl <- sys.calls(); cl <- cl[-length(cl)]
      if (identical(pf, globalenv())) {
        ev <- which(vapply(cl, function(x) is.call(x) && identical(x[[1]], quote(eval)), TRUE))
        d <- if (length(ev)) max(ev) else 0L
      } else {
        m <- which(vapply(fr, function(x) identical(x, pf), TRUE))
        d <- if (length(m)) max(m) else length(fr)
      }
      w <- if (which > 0) which else d + which
      if (which > 0 && w > d) {
        e <- new.env(parent = emptyenv())
        e$ofile <- normalizePath(fa, mustWork = FALSE)
        message("[v4i5-Z4] sys.frame(", which, ")$ofile -> ", e$ofile)
        return(e)
      }
      if (w == 0) return(globalenv())
      if (w < 0) stop("not that many frames on the stack")
      f0(w)
    }
    environment(sf) <- list2env(list(f0 = f0, fa = fa), parent = ns)
    unlockBinding("sys.frame", ns); assign("sys.frame", sf, envir = ns); lockBinding("sys.frame", ns)
  }
})

# code-v4infra5 Z10: an ABSOLUTE input path that does not exist here (author-machine path such as C:/Users/.../data/x.csv)
# is resolved by the existing longest-suffix rule (verify.compat .resolve: the longest trailing part of the path that
# exists under the script folder, the run root, or up to two parents). Reads only; relative paths and writes unchanged.
# Covers base connections (file/gzfile/bzfile/xzfile, so read.csv, readRDS, load, readLines ...) and common readers.
local({
  .z10 <- function(p) {
    if (!is.character(p) || length(p) != 1 || is.na(p) || !nzchar(p)) return(p)
    if (!grepl("^(/|~|[A-Za-z]:[/\\\\]|\\\\\\\\)", p) || file.exists(p)) return(p)
    e <- getOption("verify.compat.env")
    if (is.null(e) || !is.function(e$.resolve)) return(p)
    r <- tryCatch(e$.resolve(p), error = function(err) p)
    if (is.character(r) && length(r) == 1 && !identical(r, p) && file.exists(r)) {
      message("[v4i5-Z10] ", p, " -> ", r)
      return(r)
    }
    p
  }
  ns <- baseenv()
  for (nm in c("file", "gzfile", "bzfile", "xzfile")) {
    f1 <- get(nm, envir = ns)
    f <- function(description = "", open = "", ...) {
      if (!(is.character(open) && grepl("[wa]", open))) description <- .z10(description)
      f1(description, open, ...)
    }
    environment(f) <- list2env(list(f1 = f1, .z10 = .z10), parent = ns)
    try({ unlockBinding(nm, ns); assign(nm, f, envir = ns); lockBinding(nm, ns) }, silent = TRUE)
  }
  hookr <- function(pkg, fns) {
    h <- function(...) {
      g <- asNamespace(pkg)
      for (nm in fns) {
        if (!exists(nm, envir = g, inherits = FALSE)) next
        o <- get(nm, envir = g)
        f <- function(...) {
          cl <- sys.call()
          cl[[1]] <- o
          if (length(cl) > 1) {
            nmz <- names(cl)
            n1 <- if (is.null(nmz)) "" else nmz[2]
            if (n1 %in% c("", "file", "path", "input", "data_file")) {
              v <- tryCatch(eval(cl[[2]], parent.frame()), error = function(e) NULL)
              if (is.character(v) && length(v) == 1) { r <- .z10(v); if (!identical(r, v)) cl[[2]] <- r }
            }
          }
          eval(cl, parent.frame())
        }
        environment(f) <- list2env(list(o = o, .z10 = .z10), parent = g)
        try({ unlockBinding(nm, g); assign(nm, f, envir = g); lockBinding(nm, g) }, silent = TRUE)
        pe <- paste0("package:", pkg)
        if (pe %in% search()) { e <- as.environment(pe); if (exists(nm, envir = e, inherits = FALSE)) try({ unlockBinding(nm, e); assign(nm, f, envir = e); lockBinding(nm, e) }, silent = TRUE) }
      }
    }
    if (isNamespaceLoaded(pkg)) h() else setHook(packageEvent(pkg, "onLoad"), h)
  }
  hookr("haven", c("read_dta", "read_sav", "read_sas", "read_por", "read_xpt", "read_stata", "read_spss"))
  hookr("readxl", c("read_excel", "read_xlsx", "read_xls", "excel_sheets"))
  hookr("data.table", c("fread"))
  hookr("readr", c("read_csv", "read_csv2", "read_tsv", "read_delim", "read_rds", "read_lines"))
  hookr("foreign", c("read.dta", "read.spss"))
})
