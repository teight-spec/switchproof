# Frontend Conventions

All offline reports and local studio pages share a single base stylesheet, document shell, and inline client helper in `switchproof/web.py`. Workspace modules layer only their domain palette and layout styles on top.

## Invariants

1. **Visible keyboard focus.** `:focus-visible` covers `a`, `button`, `input`, `select`, `textarea`, `summary`, and focusable containers via `--focus`. No module strips `outline` without providing a `:focus-visible` rule in the same scope.
2. **Reduced motion.** `@media (prefers-reduced-motion: reduce)` collapses transitions and animations to `1ms` and resets `scroll-behavior` to `auto`.
3. **Explicit async feedback.** Every local review action exposes text loading, completion, and error states through `role="status"` or `role="alert"` regions with semantic tones.
4. **Explicit uncertainty.** Unresolved or missing outcomes remain visibly labeled (`MORE_EVIDENCE`, `HOLD`, `AUDIT`, `WAITING`, or explicit unknown counts) rather than defaulting to zero.
5. **Touch targets and responsive layout.** Narrow viewports keep primary buttons at least `44px` tall and collapse multi-column forms and proof grids into a single column without horizontal overflow.
6. **Document landmarks and print support.** Every page provides a skip link to `<main tabindex="-1">`, semantic table headers (`<thead>`/`<tbody>`), keyboard-focusable scroll wrappers, and print rules that avoid clipping wide tables.
7. **Zero external runtime dependencies.** Generated HTML pages inline all styles and scripts and never emit external URLs.

## Verification

- `python3 -m unittest tests.test_frontend_conformance` checks focus-ring coverage, reduced-motion support, shared stylesheet usage across all studio/report modules, skip links, `<main tabindex="-1">`, and offline self-containment.
- `python3 scripts/build.py` rebuilds the zipapp (`dist/switchproof.pyz`) from the explicit module allowlist.
