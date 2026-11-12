# Omi kit provenance

- Upstream: <https://github.com/tahayvr/omi>
- Commit: `7685f92a17e8db23460782351bb9f4a84f6fe007` (2026-10-17)
- Files copied verbatim from `kit/` and the repository root `LICENSE`:
  `kit.json` (upstream `kit/omi.json`), `omi.js` (upstream `kit/omi.js`),
  `omi.schema.json`, `conformance.json`, `README.md`, `LICENSE`.
- Player location: `vendor/avatars/lib/omi.js` (one shared copy for every
  character).

SHA-256:

```
ddecd5d4db25b82bfa4a723fa51a8023f633d3eb00671c553525c5950c4b3ce3  kit.json
c9860fd8cb28160d91d4152206a8340c5312ac30e6a849d8237fa4a5712aa22f  ../lib/omi.js
f4f0b5eebf20a3aa7787528fe09d8dc875f227c465533f37911ee54227b0c88b  omi.schema.json
ed10494660f5e0cb05e7855494e7d2bb132dc2df62ae750ce0673c75877a6d1c  conformance.json
d9bc5f19ff3b0e069e9c527177eff8579b75b10c58c236f90ee74a12341e2a2c  README.md
94a7e502b77b00b11897c5a33bad8f2c4cc3e06fc4dbb889a5e67691eff9e484  LICENSE
```

Do not edit these files. `tools/avatars/check.js` verifies the player and the
kit against the upstream conformance data, and `mise run check` fails if the
vendored copy drifts.

The upstream `LICENSE` covers the source code under MIT. It does **not** grant
a license to the Omi design or the Omarchy logo; those remain with their
owners. Ghostmi and any other character in this repository are original
designs under this repository's MIT license.
