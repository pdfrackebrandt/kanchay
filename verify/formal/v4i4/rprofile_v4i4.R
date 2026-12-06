
# code-v4infra4 Y1: create a missing output directory when a script writes to a RELATIVE path whose folder the
# package does not ship (file/gzfile/bzfile/xzfile opened for writing, graphics devices, ggplot2::ggsave).
# Y4: runtime package-repository calls in the offline sandbox: install.packages / update.packages become no-ops for
# packages that are already installed (all packages are pre-installed outside the sandbox) and a CRAN mirror option
# is set so "trying to use CRAN without setting a mirror" cannot occur.
local({
  .y1_mk <- function(p) {
    if (is.character(p) && length(p) == 1 && !is.na(p) && nzchar(p) && !grepl("^(/|~|[A-Za-z]:|[a-z]+://)", p)) {
      d <- dirname(p)
      if (nzchar(d) && d != "." && !dir.exists(d)) {
        ok <- try(dir.create(d, recursive = TRUE, showWarnings = FALSE), silent = TRUE)
        if (isTRUE(ok)) message("[v4i4-Y1] created ", d)
      }
    }
  }
  ns <- baseenv()
  wrapw <- function(nm) {
    f0 <- get(nm, envir = ns)
    f <- function(description = "", open = "", ...) {
      if (is.character(open) && grepl("[wa]", open)) .y1_mk(description)
      f0(description, open, ...)
    }
    environment(f) <- list2env(list(f0 = f0, .y1_mk = .y1_mk), parent = ns)
    unlockBinding(nm, ns); assign(nm, f, envir = ns); lockBinding(nm, ns)
  }
  for (nm in c("file", "gzfile", "bzfile", "xzfile")) try(wrapw(nm), silent = TRUE)
  options(repos = c(CRAN = "https://cloud.r-project.org"))
  .y4 <- function(orig) function(pkgs, ...) {
    if (missing(pkgs)) return(invisible(NULL))
    have <- vapply(pkgs, function(p) nzchar(system.file(package = p)), TRUE)
    if (all(have)) { message("[v4i4-Y4] skipped runtime install of installed: ", paste(pkgs, collapse = ", ")); return(invisible(NULL)) }
    orig(pkgs, ...)
  }
  setHook(packageEvent("utils", "onLoad"), function(...) NULL)
  u <- asNamespace("utils")
  for (nm in c("install.packages")) {
    o <- get(nm, envir = u); f <- .y4(o)
    unlockBinding(nm, u); assign(nm, f, envir = u); lockBinding(nm, u)
    if ("package:utils" %in% search()) { e <- as.environment("package:utils"); unlockBinding(nm, e); assign(nm, f, envir = e); lockBinding(nm, e) }
  }
  upd <- function(...) { message("[v4i4-Y4] skipped update.packages (offline sandbox)"); invisible(NULL) }
  unlockBinding("update.packages", u); assign("update.packages", upd, envir = u); lockBinding("update.packages", u)
  if ("package:utils" %in% search()) { e <- as.environment("package:utils"); unlockBinding("update.packages", e); assign("update.packages", upd, envir = e); lockBinding("update.packages", e) }
  gd <- function(pkg, nm, argn) {
    hook <- function(...) {
      g <- asNamespace(pkg)
      if (!exists(nm, envir = g, inherits = FALSE)) return(invisible())
      o <- get(nm, envir = g)
      f <- function(...) { a <- list(...); p <- if (!is.null(a[[argn]])) a[[argn]] else if (length(a) && is.null(names(a)[1]) || (length(a) && names(a)[1] == "")) a[[1]] else NULL
        if (identical(nm, "ggsave") && !is.null(a[["path"]]) && is.character(p)) p <- file.path(a[["path"]], p)
        .y1_mk(p); o(...) }
      environment(f) <- list2env(list(o = o, .y1_mk = .y1_mk, argn = argn, nm = nm), parent = g)
      unlockBinding(nm, g); assign(nm, f, envir = g); lockBinding(nm, g)
      pe <- paste0("package:", pkg)
      if (pe %in% search()) { e <- as.environment(pe); if (exists(nm, envir = e, inherits = FALSE)) { unlockBinding(nm, e); assign(nm, f, envir = e); lockBinding(nm, e) } }
    }
    # default packages (grDevices) are loaded now so their exports are patched before the later attach
    if (isNamespaceLoaded(pkg) || pkg == "grDevices") hook() else setHook(packageEvent(pkg, "attach"), hook)
  }
  gd("ggplot2", "ggsave", "filename")
  for (d in c("pdf", "png", "jpeg", "tiff", "bmp", "svg", "cairo_pdf", "postscript")) gd("grDevices", d, if (d %in% c("pdf", "postscript", "cairo_pdf", "svg")) "file" else "filename")
})
