# Configuration

Generate the default JSON configuration:

```sh
python reqtable.pyz --print-default-config > reqtable.json
```

Pass it with `--config reqtable.json`. Explicit command-line options override configuration values.

## Columns in each view

In a report with traceability, `columns.views` chooses the columns of a view and their order. `visible` columns show from the start. `optional` columns start hidden and can be turned on in the **Columns** menu. Columns in neither list are not offered in that view. The ID always comes first.

```json
{
  "columns": {
    "views": {
      "verification": {
        "visible": ["Requirement", "Verification Method", "Verified by", "Compliance"],
        "optional": ["Priority", "Acceptance Criteria"]
      }
    }
  }
}
```

The views are `requirements`, `verification`, `tests`, `test-plans`, `activities`, `sources`, `changes`, `terms`, `values` and `all`. A view you leave out keeps its usual columns. The report warns about a listed column that the table does not have. The GUI's **Import several tables from one workbook** task writes these settings from its **Columns in each view** section.
