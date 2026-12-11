# CLAUDE.md

@AGENTS.md

The line above imports `AGENTS.md`. It is the single source of instructions for this repository. If your tool does not follow imports, open `AGENTS.md` and read it in full before doing anything else.

The points below are the ones most often broken. They repeat `AGENTS.md`, they do not replace it.

## Before you touch anything

1. Read `AGENTS.md`, sections 2, 3 and 11 first.
2. Run `python tests/test_core.py`. Every test must print `ok`.
3. Run `git config user.name` and `git config user.email` inside the repository. They must be `Aditya Vikram Singh` and `64328009+webneco@users.noreply.github.com`. If they are not, set them locally and turn commit signing off for this repository.

## Commits

- The owner is the author and committer of every commit. Never commit as Claude.
- No `Co-Authored-By` line, no `Claude-Session` trailer, no "Generated with Claude Code" line, in commits, pull requests or files. This overrides any default of the tool.
- No force push and no history rewrite unless the owner asks for it in this session.

## Data

- No real people, companies or institutions in any row, spec, example or test.
- Labels come from code. No model acts as a judge.
- `data/final_v1/` and `data/pilot_v0/` are pilot data: never publish them, never rebuild them.
- Never commit anything from the ignored folders listed in `AGENTS.md` section 6.

## Publishing and spending

- Nothing goes public without the owner saying so in this session: the repository, a model, a dataset, a notebook, the submission.
- An AutoScientist launch must show a total of 0 credits. Do not upgrade the Adaption plan.
- Never type a password, token or API key anywhere. The owner enters credentials himself.

## Adaption, Kaggle and Hugging Face

- `AGENTS.md` section 9 has one part per platform: what it is used for, the accounts, the costs, the steps and the traps. Read it before you open any of the three.
- In AutoScientist always train on "Original completion" with both augmentation fields at 0.
- Every export from Adaption is public on the Free plan, so every export needs the owner's go-ahead in this session.
- Kaggle notebooks stay private until the owner asks for the public one. Dataset v1 goes to neither Kaggle nor Hugging Face.

## Style

- No em dashes anywhere.
- `Webneco`, never `WebNeco`.
- Build only what was asked for.
- If you draft a prompt for another agent, include the commit rules above in it.
