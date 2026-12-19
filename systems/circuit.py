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
ARROWS = {"arrow_left": (-1, 0), "arrow_right": (1, 0),
          "arrow_up": (0, -1), "arrow_down": (0, 1)}


class Circuit:
    def __init__(self, outdoors):
        self.size = n = 6 if outdoors else 5
        flip = randrange(8)

        def rotate(char):
            y, x = divmod(int(char, 36), n)
            if flip & 1:
                x, y = y, x
            return (n-1-x if flip & 2 else x, n-1-y if flip & 4 else y)

        self.solution = [list(map(rotate, route)) for route in choice(YARD if outdoors else HOUSE)]
        shuffle(self.solution)
        self.cells = {p for route in self.solution for p in route}
        self.terminals = {p: i for i, route in enumerate(self.solution) for p in (route[0], route[-1])}
        self.paths = [[], [], []]
        self.locked = set()
        self.cursor = self.solution[0][0]
        self.drawing = None
        self.focus = 24 if outdoors else 18
        self.error = ""
        self.fault = 0

    def connected(self, i):
        path = self.paths[i]
        return len(path) > 1 and path[-1] in self.terminals

    @property
    def used(self):
        return sum(map(len, self.paths))

    @property
    def solved(self):
        return all(self.connected(i) for i in range(3))

    def assist(self):
        i = next(i for i, path in enumerate(self.paths)
                 if path != self.solution[i] and path[::-1] != self.solution[i])
        for j, path in enumerate(self.paths):
            if set(path).intersection(self.solution[i]):
                path.clear()
        self.paths[i] = self.solution[i].copy()
        self.locked.add(i)
        self.drawing = None

    def reject(self, reason):
        self.fault = .7
        self.error = reason

    def touch(self, cell, start=False):
        self.cursor = cell
        i = self.drawing
        terminal = self.terminals.get(cell)
        if start and terminal is not None:
            if terminal in self.locked:
                self.reject("Overclocked")
                return
            self.drawing = terminal
            self.paths[terminal] = [cell]
            return
        if start:
            for j, path in enumerate(self.paths):
                if cell in path and j not in self.locked:
                    del path[path.index(cell)+1:]
                    self.drawing = j
                    return
        if i is None:
            return
        path = self.paths[i]
        x, y = path[-1]
        if cell == (x,y):
            return
        if cell in path:
            del path[path.index(cell)+1:]
            return
        if x != cell[0] and y != cell[1]:
            return
        self.fault = 0
        # Fill fast straight mouse strokes, checking every intermediate contact.
        dx = (cell[0] > x) - (cell[0] < x)
        dy = (cell[1] > y) - (cell[1] < y)
        while (x,y) != cell:
            x, y = x+dx, y+dy
            p = (x,y)
            if p not in self.cells:
                return self.reject("Blown contact")
            if self.terminals.get(p, i) != i or any(p in route for route in self.paths):
                return self.reject("Wires cannot cross")
            path.append(p)
            if p in self.terminals:
                self.drawing = None
                return

    def input(self, key):
        if isinstance(key, tuple):
            mode, cell = key
            self.touch(cell, mode == "start")
        elif key in ARROWS:
            delta = ARROWS[key]
            point = tuple(a+b for a,b in zip(self.cursor, delta))
            if min(point) >= 0 and max(point) < self.size:
                self.touch(point)
        elif key == "space":
            if self.drawing is None:
                self.touch(self.cursor, True)
            else:
                self.drawing = None
        elif key in (1, 2, 3):
            self.touch(self.solution[key-1][0], True)
        elif key == "backspace":
            if self.drawing is not None:
                path = self.paths[self.drawing]
                if len(path)>1:
                    path.pop()
                self.cursor = path[-1]
            else:
                for j, path in enumerate(self.paths):
                    if j not in self.locked:
                        path.clear()
