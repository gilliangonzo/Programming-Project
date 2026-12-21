"""The artist's modular Dark Santa, animated on the original skeleton."""
from panda3d.core import Material, Vec4
from entities.yob import Yob
from entities.yob_visual import YobVisual


class GroundedVisual(YobVisual):
    """Keep the lower boot on the floor through animation blends and body lean."""

    def __init__(self, path, parent, chase_speed):
        super().__init__(path, parent, chase_speed)
        # Geometry is already weighted to the rig. Keep its authored bind pose.
        self.parts = {}
        for name in ("Yob_Eyes", "Yob_Lenses", "Eyes", "Horn_L", "Horn_R",
                     "Mantle", "Mantle_Trim", "Beard_Clumps", "Bell", "Chain"):
            path_node = self.model.find(f"**/{name}/+GeomNode")
            if path_node.is_empty():
                raise ValueError(f"Missing Dark Santa mesh {name}")
            self.parts[name] = path_node
        self.eyes = self.parts["Eyes"]
        self.eye_material = Material(self.eyes.find_material("*"))
        self.eye_emission = Vec4(self.eye_material.get_emission())
        self.eyes.set_material(self.eye_material, 1)
        self.transform(1)
        self.motion.set_scale(1.15)
        self.soles = []
        if self.actor:
            for name in ("foot.L","foot.R","toe.L","toe.R"):
                joint = self.actor.expose_joint(None,"modelRoot",name)
                if joint:
                    self.soles.append((joint,joint.get_z(parent)))

    def transform(self, amount):
        if not self.actor or amount == getattr(self, "darkness", None):
            return
        self.darkness = amount
        # Keep the brass frames. Only the original eyes and glass disappear.
        for name in ("Yob_Eyes", "Yob_Lenses"):
            part = self.parts[name]
            part.hide() if amount >= .47 else part.show()
        for name, threshold in (("Mantle", .25), ("Mantle_Trim", .25), ("Chain", .31),
                                ("Bell", .31), ("Beard_Clumps", .39), ("Eyes", .47),
                                ("Horn_L", .54), ("Horn_R", .59)):
            part = self.parts[name]
            part.show() if amount >= threshold else part.hide()

    def update(self, dt, state, *args, **kwargs):
        super().update(dt,state,*args,**kwargs)
        if not self.soles:
            return
        self.actor.update(force=True)
        parent = self.motion.get_parent()
        self.alignment.set_pos(0,0,0)
        gap = min(joint.get_z(parent)-sole for joint,sole in self.soles)
        # Preserve a brief flight phase in the running gait.
        suspension = min(.035,max(0,gap)) if state == "chase" else 0
        self.alignment.set_z(parent, self.alignment.get_z(parent)-gap+suspension)


class DarkSanta(Yob):
    hearing, sight, walk, stride = 1.34, 10, 1.02, .884
    CHASE_SPEED = 4.72
    WINDUP, RUSH, RECOVERY = .56, 1.12, 1.82

    def load_model(self,path):
        model = path.parent / "dark_santa" / "dark_santa_modular_full.glb"
        self.visual = GroundedVisual(model, self.node, self.CHASE_SPEED)

    def enrage(self,stage,point):
        self.walk = type(self).walk + stage*.14
        self.hearing = type(self).hearing + stage*.09
        if self.state != "CHASE":
            self.investigate_alert(point)
            # Follow the alarm, but break off for a real sighting or a decoy.
            self.alert = 0
