# Configuration

Generate the default JSON configuration:

```sh
python reqtable.pyz --print-default-config > reqtable.json
```

Pass it with `--config reqtable.json`. Explicit command-line options override configuration values.

## CSV record width

By default (`"csv": {"strict_columns": true}`) a record whose field count differs from the header stops the run with an error naming the record. With `"strict_columns": false`, a short record is padded with empty values and a record with extra fields is cut to the header width. A file that has cut records produces one warning that names the file, how many records lost fields, and the first such record and its ID. Records whose extra fields are all empty (trailing delimiters) produce no warning. The warning goes to standard error, and to the GUI run log; the report does not display it.

## Columns in each view

In a report with traceability, `columns.views` chooses the columns of a view and their order. `visible` columns show from the start. `optional` columns start hidden and can be turned on in the **Columns** menu. By default, optional columns come after the visible ones. To give them another place, list the columns in `order`; any column it leaves out follows. Columns in neither `visible` nor `optional` are not offered in that view. The ID always comes first.

```json
{
  "columns": {
    "views": {
      "verification": {
        "visible": ["Requirement", "Verification Method", "Verified by", "Compliance"],
        "optional": ["Priority", "Acceptance Criteria"],
        "order": ["Priority", "Requirement"]
      }
    }
  }
}
```

The views are `requirements`, `verification`, `tests`, `test-plans`, `activities`, `sources`, `changes`, `terms`, `values` and `all`. Name columns as they are stored, such as `Requirement` for a Description heading. A view you leave out keeps its usual columns. The report warns about a listed column that the table does not have. The GUI's **Import several tables from one workbook** task writes these settings from its **Columns in each view** section.

## Advice and N/A

`checks` says which requirements are advice and which words mean not applicable:

```json
"checks": {
  "advisory": {"Priority": ["Advice"]},
  "not_applicable": ["N/A", "NA", "n/a", "Not applicable"]
}
```

`advisory` names columns and the values that make a requirement advice. Nothing is advice until you set it. If the column has defined values, also add the value there. Advice needs no obligation keyword, method, linked tests or compliance, and can say N/A in any column. Broken links, undefined values and wording are still checked.

`not_applicable` lists the words, ignoring case and spaces. The list above is the default, and `[]` turns the rule off. In other records, N/A is accepted only where it is a defined value of the column. Anywhere else it counts as unanswered and gets a finding. Name, Type, the ID column, and Value and Field records are not checked. N/A cannot be combined with other values in one cell. A record whose ID is one of the words is still a link target. A defined N/A in Compliance or Result does not mean Compliant or Passed.

Set them in the file, or under **Advice and N/A** when you import several tables in the GUI. They cannot be changed in the report.
