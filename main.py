"""Exact fastest solver for the 4x4 sliding 15-puzzle.

Method
------
Additive (disjoint) pattern databases over three groups of five tiles:

    [1, 2, 5, 6, 9]   [3, 4, 7, 8, 12]   [10, 11, 13, 14, 15]

For one group, the table entry for an abstract state (the positions of the
group's five tiles plus the blank) is the fewest moves of that group's own
tiles needed to bring them home, where sliding the blank through other
tiles is free.  Every real move slides exactly one tile, belonging to
exactly one group, so the sum of the three table values never overestimates
the true number of moves: it is an admissible heuristic, and it is also
consistent (one move changes the sum by exactly one).

The tables are stored in table.txt as text.  Each entry is kept as its
excess over the group's Manhattan distance, which is always even; half the
excess, capped at 3 (excess capped at 6, which only lowers the bound), is
packed two bits per entry in base-16 index order, then LZMA-compressed and
base64-encoded.  The heuristic is Manhattan distance plus the three
excesses.

Search is A* organised in rounds by f = g + h (the heuristic makes every
child's f either equal to its parent's f or two more), deepest nodes first
inside a round, with a best-g table so no board is expanded at a worse g
than one already seen.  The first time the solved board is generated its
g is the optimum: every round below it has been fully expanded and the
heuristic never overestimates, so no shorter solution can exist.  The
answer printed is therefore proven minimal by the search itself.
"""

import base64
import lzma
import os

GROUPS = ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15))

# Neighbour cells of each cell, as (cell, 4*cell, delta-table base).
NEIGHBOURS = []
for _blank in range(16):
    _row, _col = divmod(_blank, 4)
    _cells = []
    if _row > 0:
        _cells.append(_blank - 4)
    if _row < 3:
        _cells.append(_blank + 4)
    if _col > 0:
        _cells.append(_blank - 1)
    if _col < 3:
        _cells.append(_blank + 1)
    NEIGHBOURS.append(tuple((c, 4 * c, (_blank << 8) | (c << 4)) for c in _cells))
NEIGHBOURS = tuple(NEIGHBOURS)


def load_tables():
    """Read table.txt beside this file and unpack the three tables."""
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "table.txt"), "rb") as handle:
        lines = handle.read().split()
    return [lzma.decompress(base64.b64decode(line)) for line in lines]


def build_delta():
    """Precompute per-move update constants.

    DELTA[(blank << 8) | (cell << 4) | tile] is a tuple
    (packed-index delta, board delta, group, index shift, value shift,
    Manhattan delta) for sliding `tile` from `cell` into the blank.
    The packed index holds three 24-bit fields, one per group; inside a
    field the blank position is the low nibble and the five tile positions
    follow in group order.  The packed value holds each group's excess in
    one byte.
    """
    group_of = [0] * 16
    shift_of = [0] * 16
    for group, tiles in enumerate(GROUPS):
        for place, tile in enumerate(tiles):
            group_of[tile] = group
            shift_of[tile] = 4 * (place + 1)
    delta = [None] * 4096
    for blank in range(16):
        for cell in range(16):
            step = cell - blank
            for tile in range(1, 16):
                group = group_of[tile]
                packed_delta = (
                    step * (1 + (1 << 24) + (1 << 48))
                    - (step << (24 * group + shift_of[tile]))
                )
                board_delta = (tile << (4 * blank)) - (tile << (4 * cell))
                home = tile - 1
                md_delta = (
                    abs(blank // 4 - home // 4) + abs(blank % 4 - home % 4)
                    - abs(cell // 4 - home // 4) - abs(cell % 4 - home % 4)
                )
                delta[(blank << 8) | (cell << 4) | tile] = (
                    packed_delta, board_delta, group,
                    24 * group, 8 * group, md_delta,
                )
    return delta, group_of, shift_of


TABLES = None  # loaded lazily on first non-trivial board
DELTA, GROUP_OF, SHIFT_OF = build_delta()
SOLVED = list(range(1, 16)) + [0]


def excess_of(table, index):
    """Excess over Manhattan stored for one abstract state index."""
    return ((table[index >> 2] >> ((index & 3) << 1)) & 3) << 1


def solve(board):
    """Return the minimum number of slides that solves one board."""
    global TABLES
    if board == SOLVED:
        return 0
    if TABLES is None:
        TABLES = load_tables()
    position = [0] * 16
    for cell, tile in enumerate(board):
        position[tile] = cell
    blank = position[0]
    fields = [blank, blank, blank]
    for tile in range(1, 16):
        fields[GROUP_OF[tile]] |= position[tile] << SHIFT_OF[tile]
    packed_index = fields[0] | (fields[1] << 24) | (fields[2] << 48)
    excess = [excess_of(TABLES[g], fields[g]) for g in range(3)]
    packed_value = excess[0] | (excess[1] << 8) | (excess[2] << 16)
    manhattan = sum(
        abs(position[t] // 4 - (t - 1) // 4) + abs(position[t] % 4 - (t - 1) % 4)
        for t in range(1, 16)
    )
    heuristic = manhattan + sum(excess)
    if heuristic == 0:
        return 0
    board_int = 0
    for cell, tile in enumerate(board):
        board_int |= tile << (4 * cell)

    # Node: (board, packed index, packed excess, blank, previous blank, g, h)
    root = (board_int, packed_index, packed_value, blank, blank, 0, heuristic)
    first_round = [[] for _ in range(128)]
    first_round[0].append(root)
    rounds = {heuristic: first_round}
    best_g = {board_int: 0}
    best_get = best_g.get
    tables = TABLES
    delta = DELTA
    neighbours = NEIGHBOURS

    f = heuristic
    while True:
        round_buckets = rounds.pop(f)
        next_round = rounds.get(f + 2)
        if next_round is None:
            next_round = [[] for _ in range(128)]
            rounds[f + 2] = next_round
        depth = 127
        while depth > 0 and not round_buckets[depth]:
            depth -= 1
        while depth >= 0:
            bucket = round_buckets[depth]
            if not bucket:
                depth -= 1
                continue
            board_int, packed_index, packed_value, blank, previous, g, h = bucket.pop()
            if best_get(board_int) != g:
                continue
            next_g = g + 1
            same_append = round_buckets[next_g].append
            next_append = next_round[next_g].append
            for cell, shift, base in neighbours[blank]:
                if cell == previous:
                    continue
                tile = (board_int >> shift) & 15
                packed_delta, board_delta, group, index_shift, value_shift, md_delta = (
                    delta[base | tile]
                )
                child_board = board_int + board_delta
                if best_get(child_board, 999) <= next_g:
                    continue
                best_g[child_board] = next_g
                child_index = packed_index + packed_delta
                field = (child_index >> index_shift) & 0xFFFFFF
                table = tables[group]
                new_excess = ((table[field >> 2] >> ((field & 3) << 1)) & 3) << 1
                old_excess = (packed_value >> value_shift) & 255
                child_h = h + md_delta - old_excess + new_excess
                if child_h == 0:
                    return next_g
                node = (
                    child_board,
                    child_index,
                    packed_value + ((new_excess - old_excess) << value_shift),
                    cell,
                    blank,
                    next_g,
                    child_h,
                )
                if child_h < h:
                    same_append(node)
                else:
                    next_append(node)
            if round_buckets[next_g]:
                depth = next_g
        f += 2


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = [name for name in os.listdir(input_dir) if name.endswith(".in")]
    names.sort()
    name = names[0]
    with open(os.path.join(input_dir, name), "rb") as handle:
        numbers = list(map(int, handle.read().split()))
    answers = []
    for start in range(0, len(numbers), 16):
        answers.append(str(solve(numbers[start:start + 16])))
    os.makedirs(output_dir, exist_ok=True)
    output_name = name[:-3] + ".out"
    with open(os.path.join(output_dir, output_name), "w") as handle:
        handle.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
