from math import dist
from random import choice, randrange

from systems.circuit import Circuit
from systems.navigation import clear_view


class Tasks:
    PRESSURE_ZONE = (0.57, 0.73)
    SPLICE_ZONE = (0.55, 0.69)
    pressure_zone = PRESSURE_ZONE
    splice_zone = SPLICE_ZONE

    def __init__(self, floor, noise, audio):
        self.floor, self.noise, self.audio = floor, noise, audio
        self.outdoors = getattr(floor, "outdoors", False)
        self.basement = getattr(floor, "basement", False)
        if self.basement:
            self.PROMPTS = {"T1":"HOLD TO PRIME", "T2":"WIRE RELAY", "T3":"REPEAT THE SIGNAL"}
        elif self.outdoors:
            self.PROMPTS = {"T1":"OPEN CHAIN LOCK","T2":"REWIRE GENERATOR","T3":"HOLD TO CRANK"}
        else:
            self.PROMPTS = {"T1":"HOLD TO PRESSURIZE", "T2":"REWIRE BREAKER", "T3":"REPAIR TREE LIGHTS"}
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
        self.unlocked = False
        self.done = set()
        self.saved = {}
        self.circuit = Circuit(self.outdoors or self.basement)
        if self.basement:
            self.circuit.focus = 18
        self.pins = [randrange(1,4) for _ in range(3)]
        self.melody = [randrange(1,4) for _ in range(5)]
        self.offsets = [0, choice((-.26,.16)), choice((-.14,.11))]
        self.prompt = ""
        self.spark = 0
        self.held = False
        self.cancel()

    def cancel(self):
        self.active = None
        self.phase = 0
        self.circuit.drawing = None
        self.playback = self.played = self.echo = 0
        self.lit = self.beat = None

    @property
    def switches(self):
        return tuple(self.circuit.connected(i) for i in range(3))

    @property
    def target(self):
        lo, hi = self.pressure_zone if self.active == "T1" else self.splice_zone
        step = min(2, self.saved.get(self.active, 0))
        offset = self.offsets[step]
        return lo + offset + step*.009, hi + offset - step*.009

    def steps(self, station):
        if station == "T2":
            return sum(self.switches)
        if self.outdoors and station == "T1":
            return self.pins.count(0)
        return self.saved.get(station, 0)

    @property
    def needle(self):
        return 1 - abs(self.phase % 2 - 1)

    def unlock(self, point):
        if self.outdoors:
            self.audio.play("door_creak")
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
        elif station != "T3" or self.outdoors:
            self.audio.play("task_tick", self.sources[station])

    def nearby(self, player, reach):
        point = player.body.get_pos().xy
        return next(
            (
                a["id"]
                for a in self.anchors
                if a["id"] not in self.done
                and (not (self.outdoors or self.basement) or a["id"] != "T3" or len(self.done) == 2)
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
            self.circuit.assist()
            if not self.circuit.solved:
                self.audio.play("task_tick", self.sources[station])
                return True
        elif station == "T1" and self.outdoors:
            self.pins[next(i for i,p in enumerate(self.pins) if p)] = 0
            if any(self.pins):
                self.audio.play("task_tick")
                return True
        instant = station == "T2" or station == "T1" and self.outdoors
        self.score(tuple(player.body.get_pos().xy), 3 if instant else 1)
        self.cancel()
        return True

    @property
    def sequence(self):
        return self.melody[:3 + self.steps("T3")]

    BEAT = .61
    FLASH = .38

    def repeat_lights(self):
        self.played = 0
        self.playback = .44 + self.BEAT*(len(self.sequence)-1) + self.FLASH
        self.lit = self.beat = None
        self.echo = 0

    def lights(self, dt, point, keys):
        if "space" in keys:
            self.repeat_lights()
            return
        sequence = self.sequence
        if self.playback > 0:
            self.playback = max(0, self.playback-dt)
            elapsed = self.BEAT*(len(sequence)-1) + self.FLASH - self.playback
            index = int(elapsed // self.BEAT)
            if index >= 0 and index != self.beat:
                self.beat = index
                self.audio.play("task_tick", pitch=.64+.28*sequence[index])
            self.lit = sequence[index] if index>=0 and elapsed%self.BEAT<self.FLASH else None
            # Accept a response as soon as the last note has sounded, including
            # the frame playback ends. There is no rhythm or tempo requirement.
            if self.playback and (index<len(sequence)-1 or not any(k in (1,2,3) for k in keys)):
                return
            self.playback = 0
            self.lit = self.beat = None
        self.echo = max(0, self.echo-dt)
        if not self.echo:
            self.lit = None
        for key in keys:
            if key not in (1,2,3):
                continue
            if key != sequence[self.played]:
                self.spark = .36
                self.audio.play("sabotage_zap", self.sources["T3"])
                self.noise.emit_noise(point, 12, kind="task")
                self.repeat_lights()
                return
            self.audio.play("task_tick", pitch=.64+.28*key)
            self.lit, self.echo = key, .18
            self.played += 1
            if self.played == len(sequence):
                self.score(point)
                if self.active:
                    self.repeat_lights()
                return

    def update(self, dt, player, held, reach=1.25, *, keys=()):
        point = tuple(player.body.get_pos().xy)
        pressed, released = held and not self.held, self.held and not held
        self.held = held
        self.spark = max(0, self.spark - dt)
        if self.unlocked:
            if self.basement:
                self.prompt = "RUN   /   South lift"
                return dist(point, self.exit) < 1.58
            if self.outdoors:
                self.prompt = "Run to the north iron gate!"
                return dist(point, self.exit) < 1.45
            self.prompt = "Foyer   /   Throw an ornament away from the door [Q]"
            return dist(point, self.exit) < 0.65

        selected = self.nearby(player, reach)
        self.prompt = "[E] " + self.PROMPTS[selected] if selected else ""
        if self.basement and not selected and len(self.done)<2 and dist(point,(0,24))<1.6:
            self.prompt = "LOCKED   /   Prime the boiler and wire the relay first"
        if self.active and self.active != selected:
            self.cancel()
        if pressed and selected and not self.active:
            self.active = selected
            if selected == "T3" and not self.outdoors:
                self.repeat_lights()

        if self.active == "T2":
            board = self.circuit
            board.fault = max(0, board.fault-dt)
            for key in keys:
                before, contacts = sum(self.switches), board.used
                ready = not board.fault
                board.input(key)
                if ready and board.fault and board.error != "Overclocked":
                    self.audio.play("sabotage_zap", self.sources["T2"], volume=.5)
                    self.noise.emit_noise(point, 8, kind="task")
                if board.solved:
                    self.score(point, 3)
                    break
                if before < sum(self.switches):
                    self.audio.play("sabotage_arm", volume=.55)
                elif board.used != contacts:
                    self.audio.play("task_tick", volume=.32)
        elif self.active == "T1" and self.outdoors:
            for key in keys:
                if key in (1,2,3):
                    for i in range(key-1, min(key+1,3)):
                        self.pins[i] = (self.pins[i]+1)%4
                    self.audio.play("task_tick", pitch=.72+.18*key)
                    if not any(self.pins):
                        self.score(point, 3)
                        break
        elif self.active == "T1":
            if held:
                self.phase += dt * ((1.26 if self.basement else 1.06) + .14*self.steps("T1"))
            elif released:
                if self.target[0] <= self.needle <= self.target[1]:
                    self.score(point)
                else:
                    self.audio.play("steam_vent", self.sources["T1"])
                    self.noise.emit_noise(point, 14, kind="task")
                self.cancel()
        elif self.active == "T3" and not self.outdoors:
            self.lights(dt, point, keys)
        elif self.active == "T3":
            if held:
                self.phase += dt * (.98 + .17*self.steps("T3"))
                if "space" in keys:
                    if self.target[0] <= self.needle <= self.target[1]:
                        self.score(point)
                    else:
                        self.spark = 0.19
                        self.audio.play("sabotage_zap", self.sources["T3"])
                        self.noise.emit_noise(point, 12, kind="task")
                    self.phase = 0
            elif released:
                self.cancel()
        return False
