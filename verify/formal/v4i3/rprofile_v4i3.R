
# code-v4infra3 X1: author-machine executable paths. When a command run through system()/system2(), or a tool path
# stored in options() (e.g. tikzLatex, latexcmd), is an absolute path that does not exist here (e.g.
# /Library/TeX/texbin/pdflatex, /usr/local/bin/python3, C:/Program Files/...), it is replaced by the tool of the same
# base name on PATH (Sys.which). Existing paths and relative commands are never changed.
local({
  .riv_fix <- function(x) {
    if (!is.character(x) || length(x) != 1 || is.na(x)) return(x)
    first <- sub("^\\s*[\"']?([^\"' ]+)[\"']?.*$", "\\1", x)
    if (!grepl("^(/|[A-Za-z]:[/\\\\])", first) || file.exists(first)) return(x)
    b <- sub("\\.exe$", "", basename(gsub("\\\\", "/", first)), ignore.case = TRUE)
    w <- unname(Sys.which(b))
    if (!nzchar(w)) return(x)
    message("[v4i3-X1] ", first, " -> ", w)
    sub(first, w, x, fixed = TRUE)
  }
  ns <- baseenv()
  .riv_sys <- base::system
  .riv_sys2 <- base::system2
  .riv_opt <- base::options
  newsys <- function(command, ...) .riv_sys(.riv_fix(command), ...)
  newsys2 <- function(command, ...) .riv_sys2(.riv_fix(command), ...)
  newopt <- function(...) {
    a <- list(...)
    if (length(a) && !is.null(names(a))) for (k in names(a)) if (nzchar(k) && grepl("latex|tex|cmd|path|bin|exe", k, ignore.case = TRUE)) a[[k]] <- .riv_fix(a[[k]])
    if (length(a) && !is.null(names(a)) && all(nzchar(names(a)))) invisible(do.call(.riv_opt, a)) else do.call(.riv_opt, a)
  }
  for (nm in c("system", "system2", "options")) {
    f <- switch(nm, system = newsys, system2 = newsys2, options = newopt)
    environment(f) <- environment()
    unlockBinding(nm, ns); assign(nm, f, envir = ns); lockBinding(nm, ns)
  }
})
