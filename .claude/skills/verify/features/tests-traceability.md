# Tests traceability

In a traceability report, `Test`, `Test plan` and `Verification activity` records each have their own view in the Verify group: **Tests**, **Test plans** and **Activities**. A requirement lists the tests that verify it in `Verified by`, a test names its plan in `Test plan`, and a test names its activity, by ID or Name, in a column whose Field has `Values from: Verification activity` (`Verification Activity` in the UAT data). A test's Verification Method is checked against the defined Values.

## Sub-features

- `tests-view` lists only Test records under Tests, with **Add test…** in Develop mode.
- `test-plans-view` lists only Test plan records under Test plans, with **Add test plan…** in Develop mode.
- `activities-view` lists only Verification activity records under Activities, with **Add activity…** in Develop mode.
- `record-routing` sends a followed link, Show in grid and the trace map to the view for the record's type.
- `verified-by-panel` shows a requirement's Verified by section and a test's Test plan and Verifies sections.
- `link-test` links a test to a requirement from the picker.
- `add-test` adds a Test with an optional plan through the shared record form.
- `method-check` flags an undefined Verification Method on a test.
- `coverage-check` flags a requirement value that none of its Verified by tests has.
- `activity-check` flags a test with an empty activity cell, and a test whose Verification Level shares no value with its activity's.

## How to get to it (user POV)

- Open `<URL>uat-develop.html` and choose **Tests**, **Test plans** or **Activities** in the view bar.
- Select a requirement and open **Links**, or select a test and open **Links**.
- Edit a test's Verification Method, Verification Level or Verification Activity cell.

## Driving it with the browser pane

Preconditions:

- `<URL>uat-develop.html` is loaded fresh and the harness hooks are installed.

- **Tests view.** The Verify group (`[role="group"][aria-label="Verify"]`) reads Tests, Test plans, Activities, Verification, Gates, Change requests. Click `[data-trace-view="tests"]`. The hash is `#view=tests` and `#result-count` reads `7 tests`. Body rows are the seven `TEST-` rows only. Column headers read ID, Name, Test plan, Verification Method, Verification Level, Execution, Verification Activity, Result, Reference, Requirement, with no Type column. `#trace-test-add` is visible and `#trace-test-plan-add` and `#trace-activity-add` are hidden.
- **Test plans view.** Click `[data-trace-view="test-plans"]`. The hash is `#view=test-plans`, `#result-count` reads `2 test plans`, and the rows are TP-UNIT and TP-UAT. Headers read ID, Name, Reference, Description. Only `#trace-test-plan-add` is visible. Adding a plan through it keeps the view on Test plans and adds the row.
- **Activities view.** Click `[data-trace-view="activities"]`. The hash is `#view=activities` and `#result-count` reads `2 activities`. Rows are ACT-CI-UNIT (Verification Level `Unit; Integration`) and ACT-UAT-RELEASE (`System; Acceptance`). Headers read ID, Name, Verification Level, Reference, Description. Only `#trace-activity-add` is visible, and it opens the record form titled `Add verification activity` with a `Description` label.
- **Record routing.** In Tests select TEST-CORE, open Links, and click `Automated unit tests (TP-UNIT)`. The view switches to Test plans with `#view=test-plans&record=TP-UNIT`, and TP-UNIT's panel lists five tests under `Tests`. An old `#view=tests` link still opens Tests.
- **Requirement panel.** Click `[data-trace-view="requirements"]`, select a cell in `tr[data-row-id="REQ-248"]`, click `#trace-selected-links`. `#trace-record section` with `h4` text `Verified by` lists `Traceability tests (TEST-TRACEABILITY)` and holds `[data-trace-pick="Verified by"]`, labelled `Link test…`.
- **Test panel.** In the Tests view select a cell in `tr[data-row-id="TEST-TRACEABILITY"]` and open Links. Sections `Test plan` (with `Automated unit tests (TP-UNIT)` and `[data-trace-pick="Test plan"]`) and `Verifies` (REQ-248 and others) appear.
- **Link test.** Select REQ-001, open Links, click `[data-trace-pick="Verified by"]`. `#trace-picker` lists only Test records. Click the `TEST-CORE` button in `#trace-candidates`. REQ-001's panel then shows `TEST-CORE` under Verified by, and TEST-CORE's panel lists REQ-001 under Verifies.
- **Add test.** In the Tests view click `#trace-test-add`. In `#trace-editor`, `#trace-test-plan` lists `No test plan`, then the plans. Set `#trace-record-id` to `TEST-NEW`, `#trace-record-name` to `New test`, choose `Automated unit tests (TP-UNIT)` with `form_input`, and submit Apply. `tr[data-row-id="TEST-NEW"]` exists with Test plan `TP-UNIT`. Undo with `cmd+z` removes it.
- **Method check.** Edit the Verification Method cell of `tr[data-row-id="TEST-NEW"]`, select all, type `Eyeball it`, press `Return`. The cell carries a `.trace-marker`. Clicking it opens `#finding-popover` with a message about an undefined value, and its **Show in Links** button opens `#trace-findings` with that finding marked `.trace-finding-active`.

- **Coverage check.** Select REQ-253's Verification Level cell (`Unit; System`, verified by TEST-TRACEABILITY and TEST-UAT-TRACEABILITY), press `Return`, select all, type `Unit; System; Acceptance`, press `Return`. The cell carries a `.trace-marker` whose popover lists `No test in Verified by covers “Acceptance”. Its tests have “Unit”, “System”.` Click a grid cell and press `cmd+z`: the marker is gone.
- **Activity check.** In Tests select TEST-CORE's Verification Activity cell, press `Return`, `cmd+a`, type `Release`. The suggestion list shows `ACT-UAT-RELEASE / Release UAT session`. Press `Down` and `Return`. The cell reads `ACT-UAT-RELEASE` and TEST-CORE's Verification Level cell carries a marker labelled `1 trace finding for TEST-CORE, Verification Level`, whose popover reads `TEST-CORE is at “Unit”, but its activity ACT-UAT-RELEASE is at “System”, “Acceptance”.` Then on TEST-XLSX's Verification Activity cell press `Return`, `cmd+a`, `Delete`, `Return`. The cell reads `Empty` and carries a marker whose finding is `Choose the verification activity this test belongs to.`

## Gotchas

- **Verified by** and **Test plan** are hidden in the Requirements view like the other link columns. Use All fields to see them as cells.
- Each of Tests, Test plans and Activities lists only its own record type, so a selector that finds `TP-UNIT` in Tests now fails. A Test never appears in the Systems tree because it has no `Part of`.
- A test's activity is a Values from column, not a trace link. It has no Links-panel section, and the trace map does not draw activities.
- Clicking a grid cell by coordinates in a wide table can land on the neighbouring column. Read `document.querySelector('.selected-cell').dataset.column` after the click and move with the arrow keys.
- **Reference** only becomes a clickable link for HTTP, HTTPS and mailto targets. The UAT data therefore stores repository paths as code spans, such as `` `tests/test_core.py` ``, not as relative Markdown links.
- `TEST-XLSX` and `TEST-GIT-BASELINE` verify no requirement. Their Verifies section is empty by design.
