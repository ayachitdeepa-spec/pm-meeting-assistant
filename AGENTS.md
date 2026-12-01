# AI PM Marketplace

- Keep platform-neutral workflows in plugin skills and keep host configuration in manifests.
- Put templates and reference material beside the skill that uses them. Add synthetic examples to `scenarios/` and validation to `tests/`.
- Use synthetic data for development and tests. Keep transcripts, project data, and credentials out of this workspace.
- Obtain explicit human approval before any external publishing or write. Prefer native integrations when integration work is approved.
- Run `python3 -B -m unittest discover -s tests -v` after changing the structure.
