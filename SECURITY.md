# Security Policy

## Scope

This repository is a static site (GitHub Pages) and a curated data set.
There is no server code, no user account, no login, and no secret of any
kind in the repository. The build uses only the Python standard library
plus PyYAML, and the site's only JavaScript dependencies are the vendored
sigma/graphology files under `web/vendor/`.

The realistic risks are therefore small: a compromised dependency, a
malicious link smuggled into the data, or a misconfiguration that leaks
the wrong origin (the build self-checks the last one).

## Reporting a vulnerability

Open an issue in this repository describing the problem. If it needs
discretion before a fix lands, use GitHub's private vulnerability
reporting on this repository instead of a public issue.

Please include what you found, where (file and line, or URL), and how to
reproduce it. The maintainer will review it, fix it, and credit you in
the fix if you want to be credited.
