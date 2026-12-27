# Sliding 15-Puzzle Blitz: Fastest Solver

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/LyunCwan/sliding-15-puzzle-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/LyunCwan/sliding-15-puzzle-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact solver for every board in the input file: bucket A* (deepest first
inside each f bucket) guided by six readings of additive pattern
databases — three partitions of the tiles into groups of five,
(1,5,6,9,13)/(2,3,4,7,8)/(10,11,12,14,15),
(1,2,5,6,9)/(3,4,7,8,12)/(10,11,13,14,15) and
(1,2,5,9,10)/(3,4,6,7,8)/(11,12,13,14,15), each read as-is and
transposed. The tables in `table.txt` are those pattern databases stored
as residuals from the group Manhattan sums, minimised over the blank's
cell, zlib-compressed and base64-encoded; they are unpacked once per
run, and only when a file needs them. Because a table does not depend
on the blank, a move updates only one group per reading. The bound
never overshoots the true move count, so each printed number is proven
fewest. Files whose boards are all within Manhattan distance 22 are
first tried with plain Manhattan IDA* under a node cap, falling back
to the table search if the cap is hit.
