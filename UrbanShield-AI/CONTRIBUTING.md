# Contributing

Thanks for your interest in UrbanShield AI.

1. Fork the repo and create a branch: `git checkout -b feature/short-name`.
2. Install: `pip install -r requirements-dev.txt && pip install -e .`
3. Add tests for new functions in `tests/`.
4. Run `pytest -q` and `ruff check src tests`.
5. Open a pull request describing what changed and why.

## Research integrity
- Never commit fabricated data or results.
- Synthetic data must stay clearly labelled as synthetic.
- Cite every dataset and its licence in `research/data_inventory.md`.
- Do not commit large raw rasters; document how to obtain them instead.
