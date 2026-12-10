# Point-and-click GUI

If you would rather not type commands, start the GUI:

```sh
python reqtable.pyz --gui
```

It prints an address and opens it in your browser. The home page has two parts:

- **Typical jobs.** Pick one and the GUI walks you through it task by task: start a new requirements document, share requirements for review, edit requirements in the browser, see what changed between two versions, bring in an Excel workbook, or hold a gate review. After each task it offers the next one, with the files it can reuse already filled in. A copy a reviewer sends back is the one file you always choose yourself.
- **All tasks.** Every task as a card with a one-sentence description, grouped as below. Choose one to do it on its own.

Each task is a short wizard: **Choose files**, then **Options** (some tasks also have a **Gate** page), then **Check and run**. **Next** waits, and says why, until the page has what it needs. **Back** and the step list at the top return to an earlier page, and **← All tasks** returns to the home page without losing what you entered. The browser's Back button works too. The last run of a task stays on its last page when you leave and come back, or reload, until you change one of its settings. In a typical job, the finished steps above the wizard link back to their results.

- **Make reports.** Start with **Start a new requirements document** if you have no file yet. Choose a file name, an ID prefix and which example parts to include, and it writes a starter CSV that teaches the format. It never replaces a file, so a name that is taken must be changed. Then it offers **Edit it in a Develop report**. Or make a report, or open **Edit requirements (Develop report)** to edit requirements in the browser. The report title starts as the input file's name, such as `Specs` for `data/Specs.xlsx`, or as `Specs vs Specs-v2` when comparing two versions. A title you type is kept. A settings file that sets its own title replaces the automatic one. The report and comparison options show Review and Develop as two cards.
- **Compare and review.** Compare two versions, ask **Why is a record marked changed?** to see the hidden characters behind a change you cannot see, or collect comments from a reviewed report. A mapping saved by the import task lets you compare two workbooks without choosing a table.
- **Excel workbooks.** Look inside a workbook, convert a table to CSV, or **Import several tables from one workbook**. Choose the table or sheet before the ID column; the form picks an ID-like column for you and previews the first rows so you can confirm the table. A **Mapping or settings file** chosen on the first page can name the tables instead, and then the table, sheet and header row choices are hidden. To continue from a mapping you saved earlier, choose it on the first page; **Next** loads it. The import has four pages: choose the workbook, say what each table holds, check the preview and save, then make the report. It lists every table and sheet with a role (requirements, glossary terms, allowed values such as Verification Level, tests, test plans, verification activities, column rules, systems, needs, sources, or details that fill in existing requirements by ID), prefills each column from its header, previews the result, lets you choose the columns of each view and which requirements are [advice](configuration.md#advice-and-na), and saves the `mapping.json` described under [Combine tables](excel.md#combine-tables). Add the same table twice to give it two roles. The last page, **Make a report with this mapping**, opens the report task with `-c mapping.json --traceability`.
- **Gates and sign-off.** Check whether a gate is ready, freeze a baseline (with waivers for blocked strict checks), list baselines, record a sign-off, verify a baseline, make a gate review package and import returned decisions. A "not ready" or "not approved" answer is shown as an answer, not a failure. Pick a settings file to use your own gates, or one with `"baselines": {"store": "files"}` when the file is not in a git repository. These tasks record things, so nothing runs until you press Run.

The GUI runs only on your own computer: it listens on `127.0.0.1` and needs the secret token in the printed address, so other computers and other web pages cannot use it. Press Ctrl+C in the terminal to stop it. Use `--no-browser` to print the address without opening a browser.

## Port forwarding

The GUI works through a port forward, such as the Ports panel in VS Code or `rex forward`. The forward listens on a local port of its own, and the GUI accepts `localhost`, `127.0.0.1` and `[::1]` on any port. Open the forwarded address and add the `?token=...` part of the printed address.

If a forward serves the page under another host name, such as `myspace-8765.app.github.dev`, name it with `--gui-allow-host`. Repeat the option for more names. A name matches the host part of the request on any port, ignoring case. It takes no scheme, path, port or wildcard. The token is still required, and the GUI still listens on `127.0.0.1` only.

```
python reqtable.pyz --gui --no-browser --gui-allow-host myspace-8765.app.github.dev
```

The last page of every task shows the exact command it runs, for macOS/Linux (`sh`) or Windows (PowerShell), with a Copy button. It starts on the one for your computer, and remembers your choice if you switch. The command starts with the way you started reqtable. `python3 reqtable.pyz` for the zip app, `python3 -m reqtable` from a source checkout, and plain `reqtable` when you started the installed `reqtable` command. Steps you run or add collect under **Your workflow** in the header, where you can reorder them, then copy or save them as a script (`reqtable-workflow.sh` or `reqtable-workflow.ps1`) to repeat the same work later without the GUI. A run that records something permanent (a baseline, a sign-off, imported decisions) is not added by itself, because running the script again would record it again; add it by hand if you mean that.
