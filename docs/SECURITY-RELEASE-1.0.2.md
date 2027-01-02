# ExposureLedger 1.0.2 security maintenance candidate

This source candidate updates runtime/documentation version metadata. It incorporates the dependency maintenance already on main at d2133e07c7bed946cbff6abe430e3a72f1ef558e: FastAPI 0.135.4, Starlette 1.11.2 and hash-locked application/PDF dependencies. Existing v1.0.1 tags and experimental evidence remain historical; this is not a published release.

Acceptance: run the existing Linux and Windows offline regression and browser checks, verify the checked-in browser bundle, and build/verify the disposable loopback container. Release review must identify the exact tested commit and inspect the source archive and lockfiles. No new detection behavior or production deployment is claimed.
