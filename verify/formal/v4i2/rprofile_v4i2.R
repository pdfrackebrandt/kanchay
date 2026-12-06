local({
  # code-v4infra2 C3b: runtime remotes/devtools installs cannot reach the network in the sandbox. When the requested
  # package is already installed (pre-installed on the host from the same call), the call is a no-op; otherwise it
  # fails with a labelled message, as before.
  .noop <- function(...) {
    a <- list(...)
    nm <- if (length(a)) as.character(a[[1]])[1] else ""
    nm <- sub("@.*$", "", nm); nm <- sub("^.*/", "", nm)
    if (nzchar(nm) && requireNamespace(nm, quietly = TRUE)) return(invisible(nm))
    stop("verify: not installed in the sandbox (no network): ", nm, call. = FALSE)
  }
  for (.p in c("remotes", "devtools")) local({
    p <- .p
    setHook(packageEvent(p, "onLoad"), function(...) {
      ns <- asNamespace(p)
      for (f in c("install_github", "install_version", "install_gitlab", "install_bitbucket")) {
        if (exists(f, envir = ns, inherits = FALSE)) {
          try({ unlockBinding(f, ns); assign(f, .noop, envir = ns); lockBinding(f, ns) }, silent = TRUE)
        }
      }
    })
  })
})
