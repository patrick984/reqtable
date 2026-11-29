# Verification tab (VCRM)

In a traceability report, the **Verification** tab lists requirements with ID, Requirement, Verification Method, Verification Level, Verified by and Compliance. Method cells show one slot per defined method (I A D T). Verified by cells show each test's name, its verification activity in muted text (`.vcrm-activity`) when it has one, and its Result badge. The Matrix layout's Tests column shows test IDs with results and no activities. A summary strip counts rows per Compliance value plus No compliance, No method and No linked tests. Trace findings flag a requirement marked `Compliant` while a linked test has not `Passed`.

## Sub-features

- `tab` shows the VCRM columns, the method slots, the result badges and the strip.
- `scope` keeps the tab when the System selector changes and scopes the strip.
- `compliance-check` flags Compliant with an unpassed linked test, and stays quiet when every linked test passed.
- `method-edit` opens the normal editor on the raw Verification Method text.
- `matrix` switches to the Matrix layout: an X table with Method and Level column groups, Tests, Compliance and a totals row, following the System scope.
- `matrix-export` runs Print… and Download CSV.

## How to get to it (user POV)

- Click **Verification** in the view bar (fourth in the Verify group, after Tests, Test plans and Activities).
- Pick a system in the **System** selector while on the tab.
- Edit a Compliance or Verification Method cell with `Return`, `F2` or a double-click.
- Click **Matrix** next to the System selector, then **Print…** or **Download CSV**.

## Driving it with the browser pane

Preconditions:

- `<URL>uat-develop.html` is loaded fresh and the harness hooks are installed.

- **Tab.** Click `[data-trace-view="verification"]`. It has `aria-pressed="true"`. Header cells read ID, Requirement, Verification Method, Verification Level, Verified by, Compliance. `#trace-verification-summary` reads `Not verified 267 … No linked tests 254`. `tr[data-row-id="REQ-253"] td[data-column="Verified by"]` reads `Traceability tests · CI unit test run · Passed` and `Systems and traceability browser checks · Release UAT session · Not run`.
- **Scope.** Set `#trace-system` to `system:SYS-EXTRACT` with `form_input`. The tab stays pressed, `#result-count` reads `13 requirements`, and the strip reads `Not verified 13 … No linked tests 13`.
- **Compliance check.** Select REQ-252's Compliance cell, press `Return`, `cmd+a`, `Delete`, type `Compliant`, press `Return`. No `.trace-marker` appears and the strip shows `Compliant 1`. The selection moves down a row after commit, so press `Escape` and `Up` before editing REQ-253 the same way. Its cell carries a `.trace-marker` titled `Compliant, but TEST-UAT-TRACEABILITY is “Not run”.`
- **Method edit.** Select a Verification Method cell and press `Return`. The focused textarea holds the raw text, such as `Test`, not the slots.

- **Matrix.** Click `[data-view-mode="matrix"]`. `#trace-matrix` is visible and `.table-wrap` is hidden. `#trace-matrix-table` has 267 body rows, a header with `Method` and `Level` groups over `abbr` labels I A D T and U I S A (titles Inspection … Acceptance), a legend in the caption, and a footer reading `Totals 3 1 160 121 86 30 154 14 Not verified 267`. Setting `#trace-system` to `system:SYS-EXTRACT` gives 13 rows and the caption `13 requirements · System: Comment extraction (SYS-EXTRACT) and subsystems`. Click `[data-view-mode="grid"]` to return.
- **Matrix export.** Stub `window.print` and hook `URL.createObjectURL` per SKILL.md. `#trace-matrix-print` calls print once. `#trace-matrix-csv` downloads `<report>-vcrm.csv` that starts with a UTF-8 BOM, uses CRLF, and has the header `ID,Requirement,Inspection,Analysis,Demonstration,Test,Unit,Integration,System,Acceptance,Tests,Compliance`. The REQ-253 line ends `TEST-TRACEABILITY (Passed); TEST-UAT-TRACEABILITY (Not run),Not verified`.

## Gotchas

- `cmd+a` then typing can append instead of replace in a cell editor that already had text typed into it. Press `Delete` after `cmd+a`.
- `Pass` is an alias of the test Result `Passed`, not of Compliance. Typed into Compliance it is an undefined value.
- Changed cells in a diff report show their diff markup, not the slots or badges.
- The pane cannot open a print preview. To prove print output, copy the report to the scratchpad with a load script that clicks `[data-trace-view="verification"]` and `[data-view-mode="matrix"]`, print it with `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --virtual-time-budget=5000 --user-data-dir=<scratch> --print-to-pdf=<out.pdf> file://<copy>`, and render the pages with a PDFKit script (`pdftoppm` is not installed). Expect landscape pages, the matrix on page 1, black headers, no right-edge clipping, and test IDs unbroken.
- `Blob.text()` strips a BOM. Read the first bytes with `arrayBuffer()` to see it.
