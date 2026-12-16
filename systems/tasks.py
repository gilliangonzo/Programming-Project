from math import dist

from systems.navigation import clear_view


class Tasks:
    def __init__(self, floor, noise, audio):
        self.floor, self.noise, self.audio = floor, noise, audio
        self.anchors = floor.spec["task_anchors"]
        self.sources = {}
        for anchor in self.anchors:
            source = floor.root.attach_new_node(anchor["id"])
            source.set_pos(anchor["x"], anchor["y"], anchor["z"] + 0.8)
            self.sources[anchor["id"]] = source
        door = next(d for d in floor.spec["doorways"] if d["id"] == "front_exit")
        self.exit = (door["x"], door["y"])
        self.unlocked = False
        self.reset()

    def reset(self):
        if self.unlocked:
            box = self.floor.exit_bounds
            self.floor.collision.add_box(box.center, box.size)
            self.floor.exit_panel.show()
        self.unlocked = False
        self.done = set()
        self.saved = {}
        self.active = None
        self.progress = 0
        self.prompt = ""

    def unlock(self, point):
        collision = self.floor.collision
        index = collision.bounds.index(self.floor.exit_bounds)
        collision.node.node().remove_solid(index)
        collision.bounds.pop(index)
        self.floor.exit_panel.hide()
        self.unlocked = True
        self.noise.emit_noise(point, 40)
        self.audio.play("exit_alarm", loop=True)

    def update(self, dt, player, held, reach=1.25):
        point = tuple(player.body.get_pos().xy)
        if self.unlocked:
            self.prompt = "Front exit open   /   Return to Entry Hall"
            return dist(point, self.exit) < 0.65
        nearby = next(
            (
                a
                for a in self.anchors
                if a["id"] not in self.done
                and dist(point, (a["x"], a["y"])) <= reach
                and clear_view(
                    self.floor.collision.bounds,
                    (*point, player.eye),
                    self.sources[a["id"]].get_pos(),
                )
            ),
            None,
        )
        self.prompt = ""
        if nearby:
            self.prompt = (
                "[E] "
                + {"T1": "TURN OVEN VALVE", "T2": "REWIRE BREAKER", "T3": "LIGHT THE DEAD TREE"}[
                    nearby["id"]
                ]
            )
        selected = nearby["id"] if nearby else None
        self.progress = self.saved.get(selected, 0)
        active = selected if held else None
        self.active = active
        if active:
            if int(self.progress * 2) != int((self.progress + dt) * 2) or not self.progress:
                self.audio.play("task_tick", self.sources[active])
                self.noise.emit_noise(point, 7)
            self.progress += dt
            self.saved[active] = self.progress
            if self.progress >= 3 - 1e-8:
                self.done.add(active)
                self.saved[active] = 3
                self.audio.play("task_complete")
                self.progress = 0
                self.active = None
                if len(self.done) == len(self.anchors):
                    self.unlock(point)
        return False
