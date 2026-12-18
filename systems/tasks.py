from math import dist

from systems.navigation import clear_view


class Tasks:
    TARGET_SWITCHES = (True, False, True)
    PRESSURE_ZONE = (0.57, 0.73)
    SPLICE_ZONE = (0.55, 0.69)
    pressure_zone = PRESSURE_ZONE
    splice_zone = SPLICE_ZONE
    PROMPTS = {"T1": "HOLD TO PRESSURIZE", "T2": "OPEN BREAKER", "T3": "HOLD TO CHARGE LIGHTS"}

    def __init__(self, floor, noise, audio):
        self.floor, self.noise, self.audio = floor, noise, audio
        self.outdoors = getattr(floor, "outdoors", False)
        if self.outdoors:
            self.PROMPTS = {"T1":"HOLD TO PRY CHAIN","T2":"PRIME GENERATOR","T3":"HOLD TO CRANK"}
        self.anchors = floor.spec["task_anchors"]
        self.sources = {}
        for anchor in self.anchors:
            source = floor.root.attach_new_node(anchor["id"])
            source.set_pos(anchor["x"], anchor["y"], anchor["z"] + 0.8)
            self.sources[anchor["id"]] = source
        door = next(d for d in floor.spec["doorways"] if d.get("starts_locked"))
        self.exit = (door["x"], door["y"])
        self.unlocked = False
        self.reset()

    def configure_windows(self, character):
        """Expand around each target without changing the needle speed."""
        def adjusted(zone):
            center = sum(zone) / 2
            half = character.modify_task_tolerance(zone[1] - zone[0]) / 2
            return center - half, center + half

        self.pressure_zone = adjusted(Tasks.PRESSURE_ZONE)
        self.splice_zone = adjusted(Tasks.SPLICE_ZONE)

    def reset(self):
        if self.unlocked and not self.outdoors:
            box = self.floor.exit_bounds
            self.floor.collision.add_box(box.center, box.size)
            self.floor.exit_panel.show()
        self.unlocked = False
        self.done = set()
        self.saved = {}
        self.switches = [not target for target in self.TARGET_SWITCHES]
        self.prompt = ""
        self.spark = 0
        self.held = False
        self.cancel()

    def cancel(self):
        self.active = None
        self.phase = 0

    def steps(self, station):
        if station == "T2":
            return sum(a == b for a, b in zip(self.switches, self.TARGET_SWITCHES))
        return self.saved.get(station, 0)

    @property
    def needle(self):
        return 1 - abs(self.phase % 2 - 1)

    def unlock(self, point):
        if self.outdoors:
            self.audio.play("door_creak")
        else:
            self.floor.collision.remove_box(self.floor.exit_bounds)
            self.floor.exit_panel.hide()
        self.unlocked = True
        self.noise.emit_noise(point, 40)
        self.audio.play("exit_alarm", loop=True)

    def score(self, point, amount=1):
        station = self.active
        self.saved[station] = self.saved.get(station, 0) + amount
        if self.saved[station] == 3:
            self.done.add(station)
            self.audio.play("task_complete", self.sources[station])
            self.cancel()
            self.prompt = ""
            if len(self.done) == len(self.anchors):
                self.unlock(point)
        else:
            self.audio.play("task_tick", self.sources[station])

    def nearby(self, player, reach):
        point = player.body.get_pos().xy
        return next(
            (
                a["id"]
                for a in self.anchors
                if a["id"] not in self.done
                and (not self.outdoors or a["id"] != "T3" or len(self.done) == 2)
                and dist(point, (a["x"], a["y"])) <= reach
                and clear_view(
                    self.floor.collision.bounds,
                    (*point, player.eye + player.body.get_z()),
                    self.sources[a["id"]].get_pos(),
                )
            ),
            None,
        )

    def overclock(self, player):
        station = self.nearby(player, 1.25)
        if not station:
            return False
        self.active = station
        if station == "T2":
            index = next(i for i, target in enumerate(self.TARGET_SWITCHES)
                         if target != self.switches[i])
            self.switches[index] = self.TARGET_SWITCHES[index]
            if self.steps(station) < 3:
                self.audio.play("task_tick", self.sources[station])
                return True
        self.score(tuple(player.body.get_pos().xy), 3 if station == "T2" else 1)
        self.cancel()
        return True

    def update(self, dt, player, held, reach=1.25, *, keys=()):
        point = tuple(player.body.get_pos().xy)
        pressed, released = held and not self.held, self.held and not held
        self.held = held
        self.spark = max(0, self.spark - dt)
        if self.unlocked:
            if self.outdoors:
                self.prompt = "Run to the north iron gate!"
                return dist(point, self.exit) < 1.45
            self.prompt = "Front exit open   /   Return to Grand Entry Foyer"
            return dist(point, self.exit) < 0.65

        selected = self.nearby(player, reach)
        self.prompt = "[E] " + self.PROMPTS[selected] if selected else ""
        if self.active and self.active != selected:
            self.cancel()
        if pressed and selected and not self.active:
            self.active = selected

        if self.active == "T2":
            for key in keys:
                if key not in (1, 2, 3):
                    continue
                self.switches[key - 1] = not self.switches[key - 1]
                self.audio.play("task_tick", self.sources["T2"])
                if tuple(self.switches) == self.TARGET_SWITCHES:
                    self.score(point, 3)
                    break
        elif self.active == "T1":
            if held:
                self.phase += dt * 1.06
            elif released:
                if self.pressure_zone[0] <= self.needle <= self.pressure_zone[1]:
                    self.score(point)
                else:
                    self.audio.play("steam_vent", self.sources["T1"])
                    self.noise.emit_noise(point, 14, kind="task")
                self.cancel()
        elif self.active == "T3":
            if held:
                self.phase += dt * 0.98
                if "space" in keys:
                    if self.splice_zone[0] <= self.needle <= self.splice_zone[1]:
                        self.score(point)
                    else:
                        self.spark = 0.19
                        self.audio.play("sabotage_zap", self.sources["T3"])
                        self.noise.emit_noise(point, 12, kind="task")
                    self.phase = 0
            elif released:
                self.cancel()
        return False
