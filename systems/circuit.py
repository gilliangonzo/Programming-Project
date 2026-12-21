"""Connect three pairs without crossing wires. Unused contacts are allowed."""

from random import choice, randrange, shuffle

# Each string is a continuous route in row-major base 36. Retain a verified
# solution for each board so Seth's repair ability can always make progress.
HOUSE = (
    ("678DIHGF", "KLMNOJE9", "432105ABC"),
    ("CDEJONMLKF", "A50123", "49876BGHI"),
    ("CHMNOJE", "ID876BGL", "KFA5012349"),
    ("8765AFKLMH", "GBCDINO", "JE943210"),
)
YARD = (
    ("106CIOUVWXY", "GFEDJPQRST", "MNHBA43287"),
    ("9345BHNTZYXRLK", "7DCIOPVW", "60128EFGA"),
    ("EDC6012345BHGM", "WVUOIJKLF9A", "PQRXYZTN"),
    ("DEF9345BHNTSY", "QKJIC60128", "MLRXWVPO"),
)
ARROWS = {
    "arrow_left": (-1, 0),
    "arrow_right": (1, 0),
    "arrow_up": (0, -1),
    "arrow_down": (0, 1),
}


class Circuit:
    """Manage a wiring puzzle independently of its on-screen controls."""

    def __init__(self, outdoors):
        """Choose a solvable layout before randomizing its orientation."""
        self.size = board_size = 6 if outdoors else 5
        flip = randrange(8)

        def rotate(char):
            """Reflect the entire puzzle together so routes stay connected."""
            row, column = divmod(int(char, 36), board_size)
            if flip & 1:
                column, row = row, column
            return (
                board_size - 1 - column if flip & 2 else column,
                board_size - 1 - row if flip & 4 else row,
            )

        self.solution = [
            list(map(rotate, route)) for route in choice(YARD if outdoors else HOUSE)
        ]
        shuffle(self.solution)
        self.cells = {contact for route in self.solution for contact in route}
        self.terminals = {
            contact: wire_index
            for wire_index, route in enumerate(self.solution)
            for contact in (route[0], route[-1])
        }
        self.paths = [[], [], []]
        self.locked = set()
        self.cursor = self.solution[0][0]
        self.drawing = None
        self.focus = 24 if outdoors else 18
        self.error = ""
        self.fault = 0

    def connected(self, wire_index):
        """A wire must reach a second terminal before it can count."""
        path = self.paths[wire_index]
        return len(path) > 1 and path[-1] in self.terminals

    @property
    def used(self):
        """Count contacts for the display independently of the win condition."""
        return sum(map(len, self.paths))

    @property
    def solved(self):
        """Allow unused contacts so players can find their own shorter routes."""
        return all(self.connected(wire_index) for wire_index in range(3))

    def assist(self):
        """Clear conflicting wires before the repair ability places a known route."""
        wire_index = next(
            wire_index
            for wire_index, path in enumerate(self.paths)
            if path != self.solution[wire_index]
            and path[::-1] != self.solution[wire_index]
        )
        for other_index, path in enumerate(self.paths):
            if set(path).intersection(self.solution[wire_index]):
                path.clear()
        self.paths[wire_index] = self.solution[wire_index].copy()
        self.locked.add(wire_index)
        self.drawing = None

    def reject(self, reason):
        """Show brief feedback without destroying the last valid path."""
        self.fault = 0.7
        self.error = reason

    def touch(self, cell, start=False):
        """Validate each contact even when the mouse skips several cells."""
        self.cursor = cell
        wire_index = self.drawing
        terminal = self.terminals.get(cell)
        if start and terminal is not None:
            if terminal in self.locked:
                self.reject("Overclocked")
                return
            self.drawing = terminal
            self.paths[terminal] = [cell]
            return
        if start:
            for other_index, path in enumerate(self.paths):
                if cell in path and other_index not in self.locked:
                    del path[path.index(cell) + 1 :]
                    self.drawing = other_index
                    return
        if wire_index is None:
            return
        path = self.paths[wire_index]
        column, row = path[-1]
        if cell == (column, row):
            return
        if cell in path:
            del path[path.index(cell) + 1 :]
            return
        if column != cell[0] and row != cell[1]:
            return
        self.fault = 0
        # Fill fast straight mouse strokes, checking every intermediate contact.
        column_step = (cell[0] > column) - (cell[0] < column)
        row_step = (cell[1] > row) - (cell[1] < row)
        while (column, row) != cell:
            column, row = column + column_step, row + row_step
            contact = (column, row)
            if contact not in self.cells:
                return self.reject("Blown contact")
            if self.terminals.get(contact, wire_index) != wire_index or any(
                contact in route for route in self.paths
            ):
                return self.reject("Wires cannot cross")
            path.append(contact)
            if contact in self.terminals:
                self.drawing = None
                return

    def input(self, key):
        """Route mouse and keyboard gestures through the same puzzle rules."""
        if isinstance(key, tuple):
            mode, cell = key
            self.touch(cell, mode == "start")
        elif key in ARROWS:
            delta = ARROWS[key]
            point = tuple(
                coordinate + offset for coordinate, offset in zip(self.cursor, delta)
            )
            if min(point) >= 0 and max(point) < self.size:
                self.touch(point)
        elif key == "space":
            if self.drawing is None:
                self.touch(self.cursor, True)
            else:
                self.drawing = None
        elif key in (1, 2, 3):
            self.touch(self.solution[key - 1][0], True)
        elif key == "backspace":
            if self.drawing is not None:
                path = self.paths[self.drawing]
                if len(path) > 1:
                    path.pop()
                self.cursor = path[-1]
            else:
                for other_index, path in enumerate(self.paths):
                    if other_index not in self.locked:
                        path.clear()
