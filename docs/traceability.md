# Systems and traceability pilot

## Start a new document

Write a starter CSV with example rows that teach the format.

```sh
python reqtable.pyz --new-document requirements.csv --id-prefix REQ \
  --with-glossary --with-values --with-tests --with-systems
python reqtable.pyz requirements.csv --id-column ID --traceability \
  --document-mode develop -o requirements-develop.html
```

The file name must end in `.csv`. The command refuses a name that is already taken, so it never overwrites a document. It prints what it wrote and how many records. The file is UTF-8 with a byte order mark, as the report's **Save CSV** writes it.

Without options the starter has three example requirements and one top-level system. Each requirement reads "The system shall…" and gives its **Rationale**. A blank **Type** means `Requirement`. The IDs are `REQ-001` and so on. `--id-prefix` changes `REQ`. A prefix starts with a letter and uses letters, digits, hyphens and underscores. A trailing hyphen is dropped. The prefixes of the example records (`SYS`, `TEST`, `TP`, `ACT`, `TERM`, `FIELD` and `VAL`) are not allowed.

Each option adds one part. A part adds columns and example records, and links them to the example requirements.

- `--with-glossary` adds two `Term` records, with **Definition** and **Aliases**. One requirement uses the term `TLS`.
- `--with-values` adds `Field` and `Value` records that limit **Priority** to `Must`, `Should` and `Could`, and **Verification Method** to `Inspection`, `Analysis`, `Demonstration` and `Test`. See [Allowed values](allowed-values.md).
- `--with-tests` adds one `Test plan`, one `Verification activity` and two `Test` records, and fills **Verified by**, **Test plan** and **Verification Activity**. See [Tests and verification](tests-and-verification.md).
- `--with-systems` adds a subsystem of the top-level system, and fills **Part of** and **Allocated to**.

Every combination of parts opens with no **Trace findings**. Use `--traceability` when you build the report, because the example rows use its columns. The options apply only to `--new-document`, and it cannot be combined with other modes. In the [GUI](gui.md), the task **Start a new requirements document** runs this command and then offers a Develop report.

## The pilot

Build the pilot from ReqTable's own requirements CSV.

```sh
python -m reqtable requirements-uat.csv --id-column ID --traceability \
  --document-mode develop -o requirements-uat-develop.html
python -m reqtable requirements-uat.csv --id-column ID --traceability \
  -o requirements-uat.html
```

To refresh both pilot reports and `examples/requirements-diff.html` in one step, run `python3 build_reports.py` from anywhere. Each report embeds its generation time, so a rerun changes that line even when nothing else changed.

The report opens in **Requirements** with the core writing columns, including Verification Method. The view buttons form three groups with a divider between them. **Define** holds Needs & sources, Requirements and Systems. **Verify** holds Tests, Test plans, Activities, Verification, Gates and Change requests. **Reference** holds Trace map, Glossary and All fields. Use **Columns** to show more writing fields such as Rationale, or **All fields** to see every CSV record and relationship column. The **System** selector includes all requirements, unallocated requirements, and individual systems. After you choose a system, the view includes its subsystems. Clear **Include subsystems** to see only that system. A requirement shared across systems, such as `REQ-003`, appears once in that view. The controls to the right of the view buttons change with the view and show only what applies to it, wrapping onto their own row when the window is narrow.

Select a record and use **Links** in the workspace bar, **View → Links**, or, in Develop mode, **Links** in a cell's right-click menu to open the Links panel for that record and see or add relationships. A dot in the ID cell marks records that already have links. Following a link opens the corresponding record view, and **Back to previous record** steps back through the browser history, the same as the browser's Back button. If a target is filtered out within the current grid, **Reveal in grid** shows it alongside that view. The active-filters menu can remove the exception or the system filter. The panel also reports invalid links and cycles, and the ⚑ flag in a cell opens a popover with that cell's findings. **Show all findings** in the popover opens the panel at those findings. An optional **Name** gives a requirement a short label in link lists and pickers. You can edit it in **All fields**.

The panel has two tabs. **Links** shows the record, the links it makes and the links other records make to it. **Findings** lists the trace findings of this record first, then those of other records.

In Develop mode you can edit links without opening the panel. Right-click a cell in a link column such as Allocated to or Verified by to choose targets from a searchable list, go to a linked record, or unlink it. Where a column holds several links, tick or untick them and choose **Apply**. Right-click a cell in a column with up to eight defined values, such as Verification Method or Compliance, to set a value on every selected row; a column that holds several values adds it, or removes it when every selected row has it. **New test…**, in the menu of a Verified by or ID cell, in the Links panel and in the test picker, creates a test and links it to the requirement, or to every selected requirement, without leaving the view. It shows the requirements, suggests the next test ID, and starts with the Verification Method, Verification Level and activity that they share. One Undo removes the test and its links. Right-click an ID to add a child requirement or show the record on the trace map. Shift+F10 opens the same menu.

**Trace map** shows one record at a time with what it traces to. The focused record sits in the middle. What it comes from (parent requirements, needs and sources, the requirements a test verifies, change requests that affect it) is to the left, and what comes from it (child requirements, tests, test plans) is to the right, one column per link level. Within a column, records group by type, and the order keeps lines as level as it can. Columns share the window's width, so the map never scrolls sideways. When the chosen **Depth** does not fit, a `2 more levels` marker in the column header focuses the outermost record shown on that side, and when links go further than **Depth**, `Next level` shows one more. The focused record and the selected one show their full text, up to 600 characters, with **More in Links** past that, and the systems they are allocated to as buttons. Other records show three lines. Click a record to select it and read its text in place, and double-click it or press Enter to focus it. A column with more records than fit shows a page and a `+N more` button. Lines run only between neighbouring columns, so a link between records further apart shows as `Also links to N on screen` on the card, and pointing at the card outlines those records. Breadcrumbs above the map show the last six focused records. With nothing focused, the map offers to start at the first requirement. **Category** and the shared System selector remove requirements outside them, and each column says how many its filters hid. A system button on a card applies that system. **Layers** hides record types or link types, and **Highlight** and **Find on map** only dim records. Enter in Find focuses the first match. Right-click a record, press Shift+F10, or use its `⋯` button for Focus here, Links and Show in grid, and in Develop mode for the same link actions as the Links panel. A new link appears on the map as soon as you pick its target. The Links panel's **Show on trace map** opens the map on that record. The address holds the focused record, and Back and Forward also restore the depth, pages and map filters. Systems, glossary terms and values stay in their own views.

The browser's Back and Forward buttons step through your views, Grid and Matrix layouts, system scope and record jumps. Selecting another row updates the current step without adding one. The address after `#` reopens the report at that place, for example `report.html#view=verification&mode=matrix&system=SYS-REPORT&record=REQ-003`. Copy it to share a view or bookmark it. This also works for reports opened from disk. Reports shown inside another page do not change that page's history.

In Develop mode, use **Systems** to add subsystems, rename them, move them, and delete them. The delete dialog shows affected subsystems, allocations, and owners and lets you choose how to handle each group. Use **Needs & sources** to add needs and citations. From a requirement's **Links** panel, use **Allocate to…** to select multiple systems or **Add child requirement…** to create a new row with its parent link filled in. **Rename ID…** updates incoming links and comments, and Undo restores a deletion and its links together.

Enable the pilot with `--traceability` or `"traceability": true` in the JSON configuration. The generator adds missing traceability columns. A blank `Type` means `Requirement`, and multi-value link fields use semicolon-separated IDs. Use the same flag when regenerating from a saved CSV. With the default JSON comments format, the exported comments return as annotations. See the [traceability proposal](design/requirements-traceability-proposal.md) for the schema and model.
