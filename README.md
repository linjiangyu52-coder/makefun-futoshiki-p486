# Every Shrink Earns Its Queue Slot

[![make.fun competition](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/linjiangyu52-coder/makefun-futoshiki-p486/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/linjiangyu52-coder/makefun-futoshiki-p486/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

An entry for [Futoshiki Blitz: Fastest Inequality Grid Solver](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989) on make.fun.

`main.py` reads the batch of Futoshiki puzzles from the single file in
`/input` and writes the solved grids to the matching file in `/output`.
Run by hand with no `/input`, it reads standard input and prints, so the
brief's sample command works locally.

How it stays fast:

- The inequality graph is a DAG, so the longest chain through a cell
  bounds its value before search starts: a cell with `a` cells chained
  below it and `b` above can only hold values in `[a+1, N-b]`.
- Each cell keeps a bitmask domain. A work queue propagates shrinks,
  but a cell only earns a queue slot when it becomes fixed or an
  endpoint of its domain moves — any other shrink cannot force a
  neighbour, and skipping it keeps the queue short. Fixed cells clear
  their value from the row and column; each inequality trims the
  smaller side below the larger side's maximum and vice versa,
  carrying bounds through still-empty cells.
- When propagation stalls, hidden singles in rows and columns are
  placed and propagation resumes. On sparse minimal-clue grids this
  is what keeps the search tree small.
- Branching picks the undecided cell with the fewest values left,
  ties broken by inequality degree, and copies the domain list
  (at most 64 small integers).

Verified against the kit's three public examples and against
self-generated minimal-clue 7x7 and 8x8 batches (unique solution,
no clue removable), which it solves in roughly 40-130 ms per batch
of 8-16 puzzles locally.

Run it with:

```sh
python3 main.py
```
