# Excel register import and export

Use `register_workbook.py` from the installed plugin. Both commands accept a JSON object with `session` and `project_id` on standard input and an authorized, local .xlsx file path as the command argument.

- `export PATH.xlsx` publishes a new workbook for the approved active project. It contains the seven editable register tabs, a reference-only Change History tab, and Register Metadata tying the workbook to the project and source revision. Export refuses to replace an existing file.
- `import PATH.xlsx` returns `review` and `omitted_records`. It does not modify any state. Forward the exact `review` to the existing review gate, display the proposed register operations and every omitted ID, then collect dispositions and the current explicit approval. A workbook with no operations needs no approval or write. When cloud storage is active, use the latest canonical cloud session for the proposal and persist the resulting approved snapshot through that workflow.

To update records, export from the current approved state, edit the desired cells, leave the metadata and existing IDs in place, then return the edited workbook. Blank cells and absent rows leave approved records and fields unchanged. Use the word `Unspecified` to explicitly replace an editable value. Read-only provenance, dates recorded by the system and change history stay in canonical state.

An unbound workbook with recognized register sheet names can propose new records. The ID column preserves supplied IDs and assigns an ID when blank. Additional text columns are stored as extra fields. If an existing ID needs changes, start from a fresh export. Existing source revisions, histories and approvals cannot be restored from a spreadsheet upload. Excel dates should be typed as dates or ISO text and identifiers should be stored as text. The interchange accepts .xlsx files and values rather than formula results.
