# SQL Server Plan Viewer (offline)

One self-contained HTML file that draws SQL Server execution plans (ShowPlan XML), similar to SSMS and Paste The Plan.
It needs no server and makes no network calls, so plans never leave your machine.

## Use
Open `sqlplan-viewer.html` in a browser, then paste the XML, open a `.sqlplan` / `.xml` file, or drop one on the page.
Plans come from SSMS, DataGrip (Explain Plan → Raw), `SET STATISTICS XML ON`, `sys.dm_exec_query_plan`, Query Store,
sp_BlitzCache or sp_WhoIsActive.

- Diagram like SSMS: cost %, actual vs estimated rows, warnings, parallel / batch badges; hover for a tooltip, click for every property.
- Missing indexes as `CREATE INDEX`, plus hints: key lookups, residual predicates, rows read ≫ rows returned, misestimates.
- XML tab and paste box with colours, line numbers and a minimap.
- Find operators (`/`), arrow-key navigation, ⌘/Ctrl + scroll zoom, Fit, drag to pan, minimap for large plans.
- History in the browser (IndexedDB): name plans, search them, back up / restore as JSON.
- Light / dark theme. Export the diagram as SVG / PNG, or the plan as `.sqlplan`.
- Press `?` for shortcuts.

## sql-toolkit
[`sql-toolkit/`](sql-toolkit/README.md) is a Java 25 command-line tool that collects diagnostics from one SQL Server
instance, in the spirit of Brent Ozar's Consultant Toolkit. It runs the First Responder Kit (sp_Blitz, sp_BlitzFirst,
sp_BlitzCache, sp_BlitzIndex, sp_BlitzLock, sp_BlitzWho, sp_BlitzBackups) plus DMV queries and writes one Excel workbook,
the `.sqlplan` files (open them in this viewer) and `.xdl` deadlock graphs, zipped. Nothing is installed on the server:
the bundled First Responder Kit 8.35 (MIT, `sql-toolkit/src/main/resources/frk/LICENSE.txt`) is created as session
temporary procedures (`#sp_Blitz…`) that SQL Server drops when the connection closes.

## Tests
`tests/run.sh` renders 55 real plans (`tests/fixtures/html-query-plan`, MIT, from
[html-query-plan](https://github.com/JustinPealing/html-query-plan)) in headless Chrome and checks operators, statements,
missing indexes, tooltips, the XML view, find, keys, export and history. Needs Google Chrome, Node 22+ and Python 3.
