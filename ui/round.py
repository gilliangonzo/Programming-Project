from math import cos, sin, tau

from panda3d.core import LineSegs

from ui.hud import Hud, card
from ui.switchboard import COLORS, GOLD, MINT, WHITE, Switchboard, dial_texture, enamel


def ring(parent, name, radius, color):
    outline = LineSegs(name)
    outline.set_color(*color)
    outline.set_thickness(2)
    outline.move_to(radius, 0, 0)
    for i in range(1, 49):
        angle = tau * i / 48
        outline.draw_to(radius * cos(angle), 0, radius * sin(angle))
    return parent.attach_new_node(outline.create())


class RoundUI:
    def __init__(self, base):
        hud = base.hud.live
        self.prompt = Hud.label(hud, "", (0, 0, -0.63), 0.041)
        self.bar = card(hud, "wire-installation", (0, 0.46, -0.686, -0.679), (0.97, 0.76, 0.45, 0.9))
        self.bar.set_x(-0.23)
        self.gift = Hud.label(hud, "CURSED GIFT   [G] DROP", (0, 0, 0.82), 0.031)
        self.panel = hud.attach_new_node("task-panel")
        self.panel.set_z(-.12)
        self.panel.set_bin("fixed", 16)
        self.steel, self.dial = enamel(), dial_texture()
        plate = card(self.panel, "backplate", (-.668,.668,-.39,.205), WHITE)
        plate.set_texture(self.steel)
        plate.set_bin("fixed",15)
        self.title = Hud.label(self.panel, "", (0,0,.093), .056)
        self.title.node().set_text_color(*GOLD)
        self.detail = Hud.label(self.panel, "", (0,0,-.31), .042)
        self.bank = self.panel.attach_new_node("indicators")
        self.lamps = []
        for i in range(3):
            socket = self.bank.attach_new_node("housing")
            socket.set_pos((i-1)*.32,0,-.077)
            bulb = card(socket,"lens",(-.109,.109,-.109,.109),WHITE)
            bulb.set_texture(self.dial)
            bulb.set_bin("fixed",17)
            pointer = socket.attach_new_node("rotor")
            tick = card(pointer,"pointer",(-.012,.012,.019,.084),WHITE)
            tick.set_bin("fixed",18)
            number = Hud.label(socket, str(i+1), (0,0,-.157), .043)
            number.set_bin("fixed",18)
            self.lamps.append((bulb, pointer))
        self.beat_row = self.panel.attach_new_node("response")
        self.beats = []
        for i in range(5):
            slot = self.beat_row.attach_new_node("beat")
            line = card(slot,"beat mark",(-.033,.033,.024,.031),WHITE)
            line.set_bin("fixed",17)
            label = Hud.label(slot,"",(0,0,.038),.04)
            label.set_bin("fixed",18)
            self.beats.append((slot,label))
        self.pressure = self.panel.attach_new_node("pressure")
        left = -0.36
        card(self.pressure, "unsafe", (left, -left, -0.165, -0.105), (0.42, 0.12, 0.1, 1))
        for i in range(21):
            x = -.36 + i*.036
            card(self.pressure,"ticks",(x-.002,x+.002,-.095,-.055 if i%5==0 else -.076),GOLD)
        self.safe = card(self.pressure, "safe", (0, 1, -0.165, -0.105), (0.24, 0.57, 0.34, 1))
        self.needle = card(self.pressure, "needle", (-0.007, 0.007, -0.184, -0.086), (0.94, 0.88, 0.73, 1))
        self.splice = self.panel.attach_new_node("splice")
        self.splice.set_z(-0.104)
        self.splice.set_scale(.9)
        self.targets = [ring(self.splice, "target-ring", .16, (.35, .72, .43, 1)) for _ in range(2)]
        self.pulse = ring(self.splice, "charge-ring", 0.16, (0.94, 0.81, 0.52, 1))
        self.spark = card(self.panel, "spark", (-0.43, 0.43, -0.265, 0.015), (0.6, 0.8, 1, 0.25))

    def install_board(self, game):
        self.board = Switchboard(game, self.dial, self.steel)

    def update(self, tasks, wire=0, carrying=False):
        station = tasks.active
        self.board.update(tasks)
        self.prompt.hide() if station else self.prompt.show()
        if self.prompt.node().get_text() != tasks.prompt:
            self.prompt.node().set_text(tasks.prompt)
        self.gift.show() if carrying else self.gift.hide()
        self.bar.set_sx(wire / 1.2)
        self.bar.show() if wire else self.bar.hide()
        if not station or station == "T2":
            self.panel.hide()
            return
        self.panel.show()
        pins = station == "T1" and tasks.outdoors
        lights = station == "T3" and not tasks.outdoors
        self.panel.set_scale(1.21 if lights else 1)
        self.bank.show() if pins or lights else self.bank.hide()
        self.beat_row.show() if lights else self.beat_row.hide()
        self.pressure.show() if station == "T1" and not pins else self.pressure.hide()
        self.splice.show() if station == "T3" and not lights else self.splice.hide()
        self.spark.show() if tasks.spark and station == "T3" else self.spark.hide()
        progress = tasks.steps(station)
        if pins:
            title = "CHAIN LOCK    /    POINT ALL THREE UP"
            detail = "1, 2, 3 turn a dial and its right neighbor   /   Esc to leave"
            for i,(bulb, pointer) in enumerate(self.lamps):
                pointer.show()
                bulb.set_scale(1)
                bulb.clear_color_scale()
                pointer.set_r(90*tasks.pins[i])
                bulb.set_color(*(GOLD if tasks.pins[i] else MINT))
        elif lights:
            title = ("SIGNAL LOCK" if tasks.basement else "TREE LIGHTS") + f"    /    {progress+1} OF 3"
            count = len(tasks.sequence)
            if tasks.spark:
                detail = "Missed a note    /    Listen again"
            elif tasks.playback:
                detail = f"Watch the {count} flashes    /    Repeat in order"
            else:
                detail = "Your turn    /    1   2   3     /     Space to replay"
            for i,(slot,label) in enumerate(self.beats):
                slot.show() if i<count else slot.hide()
                slot.set_x((i-(count-1)*.5)*.087)
                flash = tasks.playback and i == tasks.beat and tasks.lit
                entered = i < tasks.played
                label.node().set_text(str(tasks.sequence[i]) if entered or flash else "")
                slot.set_color_scale(*(MINT if entered else GOLD if flash else (.39,.42,.46,1)))
            for i,(bulb, pointer) in enumerate(self.lamps):
                pointer.hide()
                bulb.set_color(*COLORS[i])
                on = tasks.lit == i+1
                bulb.set_scale(1.12 if on else 1)
                gain = 1.6 if on else .24 if tasks.playback else .7
                bulb.set_color_scale(gain,gain,gain,1)
        elif station == "T1":
            title = "BOILER PRESSURE" if tasks.basement else "OVEN PRESSURE"
            detail = f"{progress} / 3   Release E inside green   /   Hold E again to pump"
            lo, hi = tasks.target
            self.safe.set_x(-.36 + .72 * lo)
            self.safe.set_sx(.72 * (hi - lo))
            self.needle.set_x(-0.36 + 0.72 * tasks.needle)
        else:
            title = "WINCH TENSION"
            detail = f"{progress} / 3   Hold E and tap Space between the green rings"
            for ring_node, bound in zip(self.targets, tasks.target):
                ring_node.set_scale(1 - .70 * bound)
            self.pulse.set_scale(1 - .70 * tasks.needle)
        if self.title.node().get_text() != title:
            self.title.node().set_text(title)
        if self.detail.node().get_text() != detail:
            self.detail.node().set_text(detail)
