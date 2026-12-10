# Tests and verification

## Tests

Requirements can point at the tests that verify them. A `Test plan` record groups tests, and a `Test` record is one test, script or checklist. Both are rows in the same CSV, with a **Name**, an optional description in **Requirement** and a **Reference** for the external link, for example a test-management tool URL. Only HTTP, HTTPS and mailto links render as links, so write a repository path as code, such as `` `tests/test_core.py` ``.

Open **Tests** to list every `Test` record in table order, with ID, Name, Test plan, Description, Pass Criteria, Result, Result Date, Configuration Tested, Evidence, Responsible and Reference columns, plus each constrained column the tests use, such as Verification Method, Verification Level and Execution. Open **Test plans** to list every `Test plan` record, with ID, Name, Reference and Description columns, plus each constrained column the plans use. **Description** is the heading these views give the `Requirement` column. Each view keeps its own column widths, sort and filters. Old links with `view=tests` still open Tests. In Develop mode, **Add test…** appears in Tests and offers the existing plans. **Add test plan…** appears in Test plans. Both take an ID, Name and description. Edit the other fields in the grid.

These columns record how a test was judged and what proves it. All are optional free text, and the report adds any that the CSV lacks:

- **Pass Criteria** says what must be observed for the test to pass.
- **Result Date** and **Configuration Tested** say when the latest run was and on which version or serial number.
- **Evidence** links to the report that proves the result. **Reference** links to the test itself.
- **Responsible** names the person or organisation.

Result Date, Configuration Tested and Evidence are status columns like Result, so filling them in does not count as a change to a baseline that leaves status out. A baseline made before they existed keeps the status columns it was recorded with. A requirement may use these column names too, and then they are offered in Requirements.

A requirement's **Verified by** column lists `Test` IDs. Right-click its Verified by cell, or open its **Links** panel, and choose **Link test…** to tick tests. A test's **Test plan** column holds at most one `Test plan` ID, set with **Set test plan…**. The panel shows the reverse links as **Verifies** on a test and **Tests** on a plan. The dedicated **Test plan** column keeps **Part of** for the Systems tree. Deleting a test or plan clears the links that point at it, and the confirmation lists them.

A test's constrained columns, such as **Verification Method**, are checked against the table's `Value` records like any other row, so an undefined method shows a trace finding. A requirement's constrained values must also be covered by the tests it links. When a requirement and at least one of its **Verified by** tests both fill a column such as **Verification Level**, each of the requirement's values needs a linked test with that value (aliases count as their value). For example, a requirement at `Unit; System` linked only to a `Unit` test gets the finding `No test in Verified by covers “System”`. A requirement with no linked tests, or whose tests leave the column blank, is not checked for coverage. A requirement whose Verification Method includes `Test` and whose **Verified by** is blank gets the finding `Verification Method includes “Test”, but Verified by lists no test.` on its Verified by cell. Advice and a Compliance of `Waived` are exempt, and a Verified by that names a missing record keeps its link finding instead. **Trace findings** also reports links to missing or wrongly typed records.

## Verification

Two columns record whether verification succeeded. **Compliance** belongs on requirements and says whether the requirement has been met: `Not verified`, `Compliant`, `Partially compliant`, `Non-compliant` or `Waived`. `Waived` means the need to comply with the requirement has been knowingly waived, by agreement, so it does not block a gate. **Result** belongs on tests and says how the latest run went: `Not run`, `Passed`, `Failed` or `Blocked`. Add a `Value` record for each, as in [Allowed values](allowed-values.md), to define them and to accept aliases such as `Pass` for `Passed`. Without `Value` records the trimmed cell text is used as written. The pilot's `requirements-uat.csv` defines both. Both are set by hand: ReqTable does not fill in Result from a test run or Compliance from test results.

**Trace findings** cross-check them. A requirement marked `Compliant` needs every test in its **Verified by** to have the result `Passed`. Otherwise its Compliance cell gets a finding such as `Compliant, but TEST-CORE is “Failed” and TEST-XLSX has no result.` A requirement with no linked tests is not checked for this. Compliance on a record that is not a requirement, or Result on one that is not a test, is also reported.

Open **Verification** to see the table as a verification cross-reference matrix. It lists the same requirements as the Requirements view and honours the System selector. Its columns are ID, Requirement, Acceptance Criteria, Verification Method, Verification Level, Verified by and Compliance, for those the CSV has. Verification Method shows one slot per defined method in table order, such as I, A, D and T, filled for the methods the requirement uses. Verified by shows each test by name with its Result, or `No result`. A strip above the grid counts the rows in view for each Compliance value, and for rows with no compliance, no method or no linked tests. The display is read-only. Editing a cell still opens the usual editor on its text.

The **Grid** and **Matrix** buttons switch the layout. Matrix shows a printable VCRM table with one row per requirement, an `X` under each verification method and level that applies (headed by short labels such as `I A D T` and `U I S A`, the shortest prefix that is unique within the group, with a legend above the table and the full name on hover), the linked tests with their results, and the Compliance. A totals row counts the marks per column and the rows per Compliance value. Values not defined in the table are listed in grey after the marks. Matrix lists the same rows as the grid, so the System selector and filters narrow it. **Print…** prints the title and the matrix in landscape, and **Download CSV** saves the same table as `<report name>-vcrm.csv`.

## Verification activities

A verification activity is a phase or event of verification, such as unit test runs in CI, factory acceptance testing or a user acceptance session. A Verification Level can have several activities. Factory and site acceptance testing can both be Acceptance.

An activity is a `Verification activity` record. Its **Name** is what people read. Its **Requirement** column holds a description, **Verification Level** says where on the V it sits, and **Reference** links to the evidence. It has no dates and no owner.

A test names its activity in a column that takes its values from those records. Add a `Field` record whose **Values from** is `Verification activity`. See [Allowed values](allowed-values.md#values-from-other-records). A test's cell holds the activity's ID or its Name.

```csv
ID,Type,Name,Field,Values from,Definition,Verification Level,Verification Activity
FIELD-ACTIVITY,Field,Verification Activity,,Verification activity,The event a test belongs to.,,
ACT-CI-UNIT,Verification activity,CI unit test run,,,,Unit; Integration,
TEST-CORE,Test,Core parsing tests,,,,Unit,ACT-CI-UNIT
```

Two trace findings check the link. Both apply to every column that takes its values from `Verification activity`.

- A `Test` with an empty cell gets `Choose the verification activity this test belongs to.` This applies once the table has at least one activity record.
- A `Test` whose **Verification Level** shares no value with its activity's gets a finding on its Verification Level cell, such as `TEST-X is at “Unit”, but its activity ACT-Y is at “Acceptance”.` Aliases count as the value they stand for, and both cells may list several levels. A test or activity with no level is not compared.

Open **Activities**, after **Test plans**, to list every activity with ID, Name, Verification Level, any other constrained columns the activities use, Reference and Description. The summary reads `1 activity` or `N activities`. In Develop mode, **Add activity…** appears in this view and takes an ID, Name and description.

In **Verification**, the **Verified by** cell lists each test by name, then its activity in muted text, then its result, for example `Core parsing tests · CI unit test run · Passed`. A test with no activity shows only its name and result. Matrix mode lists tests by ID, so it does not show activities.

## Verification summary

The line above the **Verification** grid counts the requirements shown, by verification method and compliance, and those with no linked tests. It follows the System selector and filters. A requirement with two methods counts under both. Advice is counted separately and never counts as missing a method, compliance or tests.
