"""YOB below the house. Fit the costume in bind space before starting any clips."""
from math import cos, pi, sin

from entities.yob import Yob
from entities.yob_visual import YobVisual
from graphics.geometry import oval, rod, surface
from world.hardware import BRASS, RUBBER

CHAR = surface("charred wool",(.045,.024,.03),.96)
BONE = surface("smoked ivory",(.65,.46,.28),.65)
COAL = surface("hot coals",(.88,.12,.014),.24,emission=(8,.19,.014))


def dress(visual):
    if not visual.actor:
        return
    visual.face = [visual.model.find("**/Yob_"+part+"/+GeomNode")
                   for part in ("Glasses","Lenses","Eyes")]
    visual.wool = visual.model.find("**/Yob_Body/+GeomNode")
    visual.curls = []
    visual.model.find("**/Yob_Body/+GeomNode").set_color_scale(.42,.21,.24,1)
    # Construct in the same reference frame as the skinned mesh. Preserve that
    # transform when switching to the joint, including the Blender axis conversion.
    mask = visual.motion.attach_new_node("iron death mask")
    collar = visual.motion.attach_new_node("scorched mantle")
    oval(mask,(0,.017,1.626),(.187,.173,.176),CHAR)
    oval(mask,(0,.137,1.583),(.156,.085,.128),RUBBER)
    oval(mask,(0,.194,1.556),(.035,.046,.063),BRASS)
    visual.mask, visual.collar = mask, collar
    for side in (-1,1):
        oval(mask,(side*.073,.187,1.606),(.081,.041,.059),CHAR)
        oval(mask,(side*.066,.225,1.596),(.042,.013,.013),COAL).set_r(-side*17)
        rod(mask,(side*.008,.225,1.614),(side*.142,.184,1.667),.018,BRASS,.03)
        rod(mask,(side*.137,.162,1.604),(side*.055,.202,1.489),.032,BONE,.014)
        for i in range(3):
            x = side*(.017+i*.029)
            rod(mask,(x,.205,1.529+i*.006),(x,.212,1.476+i*.013),.011,BONE,.005)
        # A continuous ram's curl, rooted inside the hood at the temple.
        def curl(i):
            a = 2*pi*i/26
            return (side*(.122+.244*sin(.48*a)),.036-.177*sin(a),1.702+.137*sin(a+.14)-.036*a)
        segments = []
        visual.curls.append(segments)
        for i in range(25):
            segment = mask.attach_new_node("horn")
            segments.append(segment)
            rod(segment,curl(i),curl(i+1),.089-.00336*i,BRASS if i in (3,6,9) else RUBBER,
                .086-.00336*i,12)
        for i in range(7):
            x = side*(.075+.045*i)
            oval(collar,(x,-.026,1.399-.011*i),(.112,.197,.11+.018*sin(i)),CHAR)
            oval(collar,(x,-.15,1.336-.012*i),(.104,.111,.139),CHAR)
        for i in range(11):
            u = i/10
            link = oval(collar,(side*.29*u,.323-.218*u*u,1.11+.23*u*u),(.027,.022,.032),BRASS,8)
            link.set_r(side*42*u)
    oval(collar,(0,.333,1.07),(.058,.052,.067),BRASS)
    # Keep the segmented version for the reveal and batch the finished mask for play.
    visual.changing = mask
    mask.set_name("forming mask")
    visual.mask = mask.copy_to(visual.motion)
    visual.mask.set_name("iron death mask")
    for detail,bone in ((visual.mask,"head"),(collar,"chest")):
        detail.flatten_strong()
        joint = visual.actor.expose_joint(None,"modelRoot",bone)
        detail.wrt_reparent_to(joint)
        if detail == visual.mask:
            visual.changing.wrt_reparent_to(joint)


class GroundedVisual(YobVisual):
    """Keep the lower boot on the floor through animation blends and body lean."""

    def __init__(self, path, parent, chase_speed):
        super().__init__(path, parent, chase_speed)
        dress(self)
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
        for part in self.face:
            part.hide() if amount >= .47 else part.show()
        self.wool.set_color_scale(1-.58*amount, 1-.79*amount, 1-.76*amount, 1)
        self.collar.show() if amount >= .31 else self.collar.hide()
        self.mask.show() if amount == 1 else self.mask.hide()
        self.changing.show() if .47 <= amount < 1 else self.changing.hide()
        for side, segments in enumerate(self.curls):
            for i, segment in enumerate(segments):
                segment.show() if amount >= .47+.019*i+.025*side else segment.hide()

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
        self.visual = GroundedVisual(path,self.node,self.CHASE_SPEED)

    def enrage(self,stage,point):
        self.walk = type(self).walk + stage*.14
        self.hearing = type(self).hearing + stage*.09
        if self.state != "CHASE":
            self.investigate_alert(point)
            # Follow the alarm, but break off for a real sighting or a decoy.
            self.alert = 0
