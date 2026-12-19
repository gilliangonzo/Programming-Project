"""Camera follow-through and two-link animation for story shots."""
from math import acos, atan2, cos, degrees, hypot, pi, sin

from panda3d.core import Point3

from graphics.geometry import oval, rod


def handheld(g, t, travel=0, impact=0, mix=1):
    """Offset the authored shot in lens space. Walking and breathing run at different rates."""
    camera = g.camera
    breath = sin(1.69*t + .21*sin(.78*t))
    step = 5.72*t + .13*sin(1.91*t)
    sway = .013*sin(1.23*t)+.006*sin(2.54*t)+travel*.025*sin(step)
    lift = .009*breath + .016*travel*sin(2*step-.54)
    camera.set_pos(camera, mix*sway, mix*.008*sin(1.72*t), mix*(lift+.036*impact))
    camera.set_hpr(camera, mix*(-6*sway+.055*sin(t*3.71)),
                   mix*(.11*breath+.104*travel*sin(2*step-1.3)+1.6*impact),
                   mix*(.21*sin(1.12*t)+.19*travel*sin(step-.76)-.9*impact))


class Performance:
    def __init__(self, model, character):
        self.model = model
        self.doll = doll = model.find("**/doll")
        if not doll:
            return
        self.hip = doll.attach_new_node("hip")
        self.hip.set_z(.79)
        self.trunk = self.hip.attach_new_node("torso")
        self.head = doll.find("**/head")
        self.eyes = self.head.find("**/eyes")
        for part in (doll.find("**/body"),self.head):
            part.wrt_reparent_to(self.trunk)
        self.limbs = {}
        for side in (-1,1):
            sleeve = doll.find(f"**/arm{side}")
            thigh = doll.find(f"**/foot{side}")
            arm = self.trunk.attach_new_node("shoulder")
            arm.set_pos(sleeve.get_pos(self.trunk))
            elbow = arm.attach_new_node("elbow")
            elbow.set_z(-.262)
            leg = self.hip.attach_new_node("thigh")
            leg.set_pos(thigh.get_pos(self.hip))
            knee = leg.attach_new_node("knee")
            knee.set_z(-.348)
            boot = knee.attach_new_node("ankle")
            boot.set_z(-.348)
            thigh.find("**/boot-shell").wrt_reparent_to(boot)
            thigh.remove_node()
            # Retain the character's own glove, cuff and textured boot.
            sleeve.find("**/sleeve-shell").remove_node()
            sleeve.wrt_reparent_to(elbow)
            for part, length, radius, fabric in (
                (arm,.262,.076,character.fabric), (elbow,.19,.064,character.fabric),
                (leg,.348,.081,character.trim), (knee,.348,.069,character.trim)
            ):
                segment = part.attach_new_node("cloth")
                oval(segment,(0,0,0),(radius,radius,radius),fabric,12)
                rod(segment,(0,0,0),(0,0,-length),radius,fabric,radius*.85,12)
                segment.flatten_strong()
            self.limbs[side] = arm,elbow,leg,knee,boot

    def pose(self, parent, pos, heading, t, speed=0, reach=0, turn=0, lean=0):
        model = self.model
        if model.get_parent() != parent:
            model.reparent_to(parent)
        model.show()
        model.set_pos_hpr(*pos,heading,0,0)
        if not self.doll:
            return model
        speed = min(1,abs(speed))
        phase = t*7.5
        stride = cos(phase)*speed
        breath = sin(t*2.94)
        bend = .012+.06*speed+.029*abs(stride)+.018*abs(lean)/25
        self.hip.set_pos(.018*sin(t*1.96)+.018*stride,0,.79-bend)
        self.trunk.set_hpr(-6*stride+.11*turn, lean+5*speed+1.08*breath, 2*stride+.8*breath)
        self.head.set_hpr(turn+2.2*sin(t*2.27),-4+lean*.36+2.4*sin(t*2.94-.51),1.6*sin(t*1.57))
        if self.eyes:
            self.eyes.set_sz(.12+.88*min(1,abs((t+.07)%3.29-.09)/.084))
        for side,(arm,elbow,leg,knee,boot) in self.limbs.items():
            gesture = reach if side==1 else 0
            arm.set_scale(1)
            arm.set_hpr(0, side*29*stride-.75*gesture+6+1.3*breath,-side*(6+4*speed))
            elbow.set_p(-13-19*speed-.24*gesture-6*sin(t*2.62))
            # Solve a planted ankle with knee flexion only on the returning foot.
            u = phase + (pi if side<0 else 0)
            y = .277*speed*cos(u)
            lift = .145*speed*max(0,sin(u))**2
            down = .696-bend-lift
            flex = degrees(acos(min(1,hypot(y,down)/.696)))
            thigh = degrees(atan2(y,down))-flex
            leg.set_p(thigh)
            knee.set_p(2*flex)
            boot.set_p(-thigh-2*flex-58*lift)
        return model

    def grip(self, handle, point, weight):
        """Solve the right elbow in the shoulder plane as the lever travels."""
        if not self.doll or not weight:
            return
        arm,elbow,*_ = self.limbs[1]
        delta = self.trunk.get_relative_point(handle,Point3(*point)) - arm.get_pos()
        length = delta.length()
        flex = degrees(acos(min(1,length/.512)))
        yaw = degrees(atan2(delta.x,-delta.y))
        pitch = flex-degrees(atan2(hypot(delta.x,delta.y),-delta.z))
        arm.set_scale(1+weight*min(.12,max(0,length/.512-1)))
        arm.set_hpr(yaw*weight,arm.get_p()*(1-weight)+pitch*weight,arm.get_r()*(1-weight))
        elbow.set_p(elbow.get_p()*(1-weight)-2*flex*weight)
