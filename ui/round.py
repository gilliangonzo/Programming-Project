from math import cos, sin, tau

from panda3d.core import LineSegs

from ui.hud import Hud, card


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
        self.panel.set_z(-0.26)
        card(self.panel, "backplate", (-0.46, 0.46, -0.35, 0.14), (0.023, 0.027, 0.028, 0.94))
        self.title = Hud.label(self.panel, "", (0, 0, 0.064), 0.043)
        self.detail = Hud.label(self.panel, "", (0, 0, -0.32), 0.032)
        self.switches = self.panel.attach_new_node("switches")
        self.switch_labels = [
            Hud.label(self.switches, "", ((i - 1) * 0.26, 0, -0.095), 0.037)
            for i in range(3)
        ]
        self.pressure = self.panel.attach_new_node("pressure")
        left = -0.36
        card(self.pressure, "unsafe", (left, -left, -0.165, -0.105), (0.42, 0.12, 0.1, 1))
        self.safe = card(self.pressure, "safe", (0, 1, -0.165, -0.105), (0.24, 0.57, 0.34, 1))
        self.needle = card(self.pressure, "needle", (-0.007, 0.007, -0.184, -0.086), (0.94, 0.88, 0.73, 1))
        self.splice = self.panel.attach_new_node("splice")
        self.splice.set_z(-0.115)
        self.targets = [ring(self.splice, "target-ring", .16, (.35, .72, .43, 1)) for _ in range(2)]
        self.pulse = ring(self.splice, "charge-ring", 0.16, (0.94, 0.81, 0.52, 1))
        self.spark = card(self.panel, "spark", (-0.43, 0.43, -0.265, 0.015), (0.6, 0.8, 1, 0.25))

    def update(self, tasks, wire=0, carrying=False):
        if self.prompt.node().get_text() != tasks.prompt:
            self.prompt.node().set_text(tasks.prompt)
        self.gift.show() if carrying else self.gift.hide()
        self.bar.set_sx(wire / 1.2)
        self.bar.show() if wire else self.bar.hide()
        if not tasks.active:
            self.panel.hide()
            return
        self.panel.show()
        station = tasks.active
        self.switches.show() if station == "T2" else self.switches.hide()
        self.pressure.show() if station == "T1" else self.pressure.hide()
        self.splice.show() if station == "T3" else self.splice.hide()
        self.spark.show() if tasks.spark and station == "T3" else self.spark.hide()
        if station == "T2":
            title = "FUSE BREAKER"
            detail = "Match the switches   /   Esc to back out"
            for i, label in enumerate(self.switch_labels):
                current = "UP" if tasks.switches[i] else "DOWN"
                target = "UP" if tasks.TARGET_SWITCHES[i] else "DOWN"
                text = f"[{i + 1}]  {current}\nTARGET  {target}"
                if label.node().get_text() != text:
                    label.node().set_text(text)
        elif station == "T1":
            title = "OVEN PRESSURE"
            detail = f"{tasks.saved.get(station, 0)} / 3   Release E in the green"
            lo, hi = tasks.pressure_zone
            self.safe.set_x(-.36 + .72 * lo)
            self.safe.set_sx(.72 * (hi - lo))
            self.needle.set_x(-0.36 + 0.72 * tasks.needle)
        else:
            title = "TANGLED LIGHTS"
            detail = f"{tasks.saved.get(station, 0)} / 3   Space between green rings"
            for ring_node, bound in zip(self.targets, tasks.splice_zone):
                ring_node.set_scale(1 - .70 * bound)
            self.pulse.set_scale(1 - 0.70 * tasks.needle)
        if tasks.outdoors:
            title = {"T1":"FROZEN CHAIN","T2":"GENERATOR","T3":"WINCH CABLE"}[station]
        if self.title.node().get_text() != title:
            self.title.node().set_text(title)
        if self.detail.node().get_text() != detail:
            self.detail.node().set_text(detail)
