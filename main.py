#!/usr/bin/env python3
"""Futoshiki Blitz solver: chain bounds, queue propagation, MRV search.

Reads one batch file from /input/<id>.in (the only file there) and writes
the solved grids to /output/<id>.out.  When run by hand with no /input
directory, it reads the batch from standard input and prints the grids,
so the brief's sample command works locally.

Method, per puzzle:
  * each cell keeps a bitmask domain of the values it can still take;
  * the inequality graph is a DAG, so the longest chain through a cell
    bounds its value before search even starts;
  * a work queue propagates every shrink that can matter -- a cell is
    queued only when it becomes fixed or its smallest/largest possible
    value moves, since nothing else about it can force a neighbour.
    A fixed cell removes its value from its row and column, and each
    inequality trims the smaller side below the larger side's maximum
    (and vice versa), carrying bounds through still-empty cells;
  * hidden singles in rows and columns are placed whenever propagation
    stalls, which is what keeps the search tree small on sparse grids;
  * branching picks the undecided cell with the fewest values left
    (ties broken by inequality degree) and copies the domain list,
    which is at most 64 small integers.
"""

import os
import sys

# Tables over every domain mask (values 1..8 live in bits 0..7).
POPCOUNT = [bin(m).count("1") for m in range(256)]
BIT_VALUE = [0] * 256          # the value held in a one-bit mask
MIN_VALUE = [0] * 256          # smallest value in the mask
MAX_VALUE = [0] * 256          # largest value in the mask
for _m in range(1, 256):
    MIN_VALUE[_m] = (_m & -_m).bit_length()
    MAX_VALUE[_m] = _m.bit_length()
for _v in range(1, 9):
    BIT_VALUE[1 << (_v - 1)] = _v
# MASK_BELOW[v]: bits for values < v.  MASK_ABOVE[v]: bits for values > v.
MASK_BELOW = [0] * 10
MASK_ABOVE = [0] * 10
for _v in range(10):
    MASK_BELOW[_v] = (1 << (_v - 1)) - 1 if _v >= 1 else 0
    MASK_ABOVE[_v] = 0xFF ^ ((1 << _v) - 1) if _v <= 8 else 0


def _peers_table(n):
    table = []
    for r in range(n):
        for c in range(n):
            ps = [r * n + cc for cc in range(n) if cc != c]
            ps += [rr * n + c for rr in range(n) if rr != r]
            table.append(tuple(ps))
    return table


def _units_table(n):
    units = []
    for r in range(n):
        units.append(tuple(r * n + c for c in range(n)))
    for c in range(n):
        units.append(tuple(r * n + c for r in range(n)))
    return units


PEERS = {n: _peers_table(n) for n in range(4, 9)}
UNITS = {n: _units_table(n) for n in range(4, 9)}


def propagate(dom, n, less_than, greater_than, queue):
    """Drain the work queue, shrinking domains in place.

    less_than[i]: cells that must be greater than cell i.
    greater_than[i]: cells that must be smaller than cell i.
    A shrunk cell is queued only if it became fixed or an endpoint of
    its domain moved; any other shrink cannot force a neighbour, and
    hidden singles (run separately) still see the smaller domain.
    Returns False on a contradiction.
    """
    peers = PEERS[n]
    min_value = MIN_VALUE
    max_value = MAX_VALUE
    mask_below = MASK_BELOW
    mask_above = MASK_ABOVE
    in_queue = bytearray(n * n)
    append = queue.append
    for cell in queue:
        in_queue[cell] = 1
    head = 0
    while head < len(queue):
        cell = queue[head]
        head += 1
        in_queue[cell] = 0
        mask = dom[cell]
        if mask & (mask - 1) == 0:
            # Fixed cell: its value leaves the row and column.
            for peer in peers[cell]:
                pm = dom[peer]
                if pm & mask:
                    shrunk = pm & ~mask
                    if shrunk == 0:
                        return False
                    dom[peer] = shrunk
                    if not in_queue[peer] and (
                        shrunk & (shrunk - 1) == 0
                        or min_value[shrunk] != min_value[pm]
                        or max_value[shrunk] != max_value[pm]
                    ):
                        in_queue[peer] = 1
                        append(peer)
            mask = dom[cell]
        lo = min_value[mask]
        hi = max_value[mask]
        # cell < other: other must exceed cell's minimum, and cell must
        # stay below other's maximum.
        for other in less_than[cell]:
            om = dom[other]
            shrunk = om & mask_above[lo]
            if shrunk != om:
                if shrunk == 0:
                    return False
                dom[other] = shrunk
                if not in_queue[other] and (
                    shrunk & (shrunk - 1) == 0
                    or min_value[shrunk] != min_value[om]
                    or max_value[shrunk] != max_value[om]
                ):
                    in_queue[other] = 1
                    append(other)
            shrunk = dom[cell] & mask_below[max_value[dom[other]]]
            if shrunk != dom[cell]:
                if shrunk == 0:
                    return False
                dom[cell] = shrunk
                if not in_queue[cell]:
                    in_queue[cell] = 1
                    append(cell)
        # cell > other: mirror image.
        for other in greater_than[cell]:
            om = dom[other]
            shrunk = om & mask_below[hi]
            if shrunk != om:
                if shrunk == 0:
                    return False
                dom[other] = shrunk
                if not in_queue[other] and (
                    shrunk & (shrunk - 1) == 0
                    or min_value[shrunk] != min_value[om]
                    or max_value[shrunk] != max_value[om]
                ):
                    in_queue[other] = 1
                    append(other)
            shrunk = dom[cell] & mask_above[min_value[dom[other]]]
            if shrunk != dom[cell]:
                if shrunk == 0:
                    return False
                dom[cell] = shrunk
                if not in_queue[cell]:
                    in_queue[cell] = 1
                    append(cell)
    return True


def hidden_singles(dom, n):
    """Place any value that fits in only one cell of a row/column.

    Returns the list of cells fixed this way.
    """
    fixed = []
    append = fixed.append
    for unit in UNITS[n]:
        seen_once = 0
        seen_twice = 0
        for cell in unit:
            mask = dom[cell]
            seen_twice |= seen_once & mask
            seen_once |= mask
        singles = seen_once & ~seen_twice
        while singles:
            bit = singles & -singles
            singles ^= bit
            for cell in unit:
                if dom[cell] & bit:
                    if dom[cell] != bit:
                        dom[cell] = bit
                        append(cell)
                    break
    return fixed


def settle(dom, n, less_than, greater_than, degree):
    """Alternate hidden singles with propagation, then branch."""
    while True:
        fixed = hidden_singles(dom, n)
        if not fixed:
            break
        if not propagate(dom, n, less_than, greater_than, fixed):
            return None
    return branch(dom, n, less_than, greater_than, degree)


def branch(dom, n, less_than, greater_than, degree):
    """Branch on the undecided cell with the fewest values left."""
    popcount = POPCOUNT
    best = -1
    best_count = 9
    best_degree = -1
    for cell, mask in enumerate(dom):
        count = popcount[mask]
        if count > 1 and (
            count < best_count
            or (count == best_count and degree[cell] > best_degree)
        ):
            best = cell
            best_count = count
            best_degree = degree[cell]
            if count == 2 and best_degree >= 4:
                break
    if best < 0:
        return dom
    mask = dom[best]
    while mask:
        bit = mask & -mask
        mask ^= bit
        trial = dom[:]
        trial[best] = bit
        if propagate(trial, n, less_than, greater_than, [best]):
            solved = settle(trial, n, less_than, greater_than, degree)
            if solved is not None:
                return solved
    return None


def chain_bounds(n, less_than, greater_than):
    """Longest inequality chain ending/starting at each cell.

    A cell with a chain of a smaller cells below it and b larger cells
    above it can only hold values in [a+1, n-b].
    """
    cells = n * n
    below = [0] * cells
    above = [0] * cells
    indegree = [len(greater_than[i]) for i in range(cells)]
    order = [i for i in range(cells) if indegree[i] == 0]
    head = 0
    while head < len(order):
        cell = order[head]
        head += 1
        nxt = below[cell] + 1
        for other in less_than[cell]:
            if nxt > below[other]:
                below[other] = nxt
            indegree[other] -= 1
            if indegree[other] == 0:
                order.append(other)
    for cell in reversed(order):
        nxt = above[cell] + 1
        for other in greater_than[cell]:
            if nxt > above[other]:
                above[other] = nxt
    return below, above


def solve_puzzle(n, givens, inequalities):
    cells = n * n
    less_than = [[] for _ in range(cells)]
    greater_than = [[] for _ in range(cells)]
    for a, b in inequalities:
        less_than[a].append(b)
        greater_than[b].append(a)
    below, above = chain_bounds(n, less_than, greater_than)
    full = (1 << n) - 1
    dom = []
    append = dom.append
    for i in range(cells):
        mask = full & MASK_ABOVE[below[i]] & MASK_BELOW[n - above[i] + 1]
        given = givens[i]
        if given:
            mask &= 1 << (given - 1)
        append(mask)
    degree = [len(less_than[i]) + len(greater_than[i]) for i in range(cells)]
    if not propagate(dom, n, less_than, greater_than, list(range(cells))):
        raise ValueError("unsolvable puzzle")
    solved = settle(dom, n, less_than, greater_than, degree)
    if solved is None:
        raise ValueError("unsolvable puzzle")
    return [BIT_VALUE[mask] for mask in solved]


def run(data):
    numbers = list(map(int, data.split()))
    pos = 1
    out_lines = []
    append = out_lines.append
    for _ in range(numbers[0]):
        n = numbers[pos]
        k = numbers[pos + 1]
        pos += 2
        givens = numbers[pos:pos + n * n]
        pos += n * n
        inequalities = []
        for _ in range(k):
            r1, c1, r2, c2 = numbers[pos:pos + 4]
            pos += 4
            inequalities.append((r1 * n + c1, r2 * n + c2))
        grid = solve_puzzle(n, givens, inequalities)
        for r in range(n):
            append(" ".join(map(str, grid[r * n:(r + 1) * n])))
    return "\n".join(out_lines) + "\n"


def main():
    if os.path.isdir("/input"):
        names = [name for name in os.listdir("/input")
                 if name.endswith(".in")]
        if names:
            name = sorted(names)[0]
            with open(os.path.join("/input", name), "rb") as fh:
                data = fh.read()
            result = run(data)
            os.makedirs("/output", exist_ok=True)
            with open(os.path.join("/output", name[:-3] + ".out"),
                      "w") as fh:
                fh.write(result)
            return
    data = sys.stdin.buffer.read()
    if data.strip():
        sys.stdout.write(run(data))


if __name__ == "__main__":
    main()
