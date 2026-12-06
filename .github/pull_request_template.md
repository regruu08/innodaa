## What and why
<!-- Short description and the reason for the change -->

## How it was verified
- [ ] `ruff check factory tests .agents`
- [ ] `ruff format --check factory tests .agents`
- [ ] `mypy factory tests`
- [ ] `pytest tests -v`
- [ ] Static package checks (`check_package.py` / `check_batch.py`)

## Checklist
- [ ] No secrets or populated `.env` files committed
- [ ] LF line endings preserved on `.sh`, `.patch`, `.py`, `.md`
- [ ] Docs updated if setup or behavior changed
- [ ] No unrelated changes

## Risks and follow-ups
