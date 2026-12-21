"""In-place skeletal performance for the furnace sequence."""
from math import sin, pi
from panda3d.core import Mat4, NodePath, Vec3, Vec4
from entities.player import smooth


def ramp(t,a,b):
    return smooth((t-a)/(b-a))


class Awakening:
    def __init__(self, visual):
        self.visual=visual
        actor=visual.actor
        self.controls={}
        bundle=actor.get_part_bundle("modelRoot")
        actor.update(force=True)
        # Snapshot a single stance. Every pose is relative to these joint axes, so
        # playing slowly or pausing never accumulates rotational error.
        names=["spine","chest","head","beard","hat1","hat2"]
        for side in (".L",".R"):
            names.extend(j+side for j in ("upperarm","forearm","hand","thigh","shin"))
            names.extend(finger+joint+side for finger in ("index","middle","ring","pinky")
                         for joint in ("1","2"))
        for name in names:
            joint=bundle.find_child(name)
            world=Mat4()
            joint.get_net_transform(world)
            world.set_row(3,(0,0,0,1))
            inv=Mat4(world)
            inv.invert_in_place()
            self.controls[name]=(NodePath(name),world,inv*joint.get_value())
        for name,(node,axis,base) in self.controls.items():
            actor.control_joint(node,"modelRoot",name)
        self.original={name:visual.parts[name].get_transform() for name in
                       ("Horn_L","Horn_R","Beard_Clumps","Mantle","Mantle_Trim")}
        self.body=visual.model.find("**/Yob_Body")

    def turn(self,name,pitch=0,roll=0,yaw=0):
        node,axis,base=self.controls[name]
        r=Mat4.rotate_mat(pitch,Vec3(1,0,0))*Mat4.rotate_mat(roll,Vec3(0,1,0))
        if yaw:
            r*=Mat4.rotate_mat(yaw,Vec3(0,0,1))
        node.set_mat(axis*r*base)

    def unfold(self,name,amount):
        # Scale the animated geometry about its moving root, never the floor.
        part=self.visual.parts[name]
        part.set_transform(self.original[name])
        if amount<=0:
            part.hide()
            return
        part.show()
        if amount>=1:
            return
        low,high=part.get_tight_bounds(part)
        pivot=low+(high-low)*.5
        if name.startswith("Horn"):
            pivot.x=low.x if name.endswith("L") else high.x
            pivot.z=low.z
        else:
            pivot.z=high.z
        scale=.025+.975*amount
        part.set_mat(Mat4.translate_mat(-pivot)*Mat4.scale_mat(scale)*
                     Mat4.translate_mat(pivot)*self.original[name].get_mat())

    def pose(self,t):
        v=self.visual
        charge=ramp(t,4,16)
        compress=ramp(t,6,11)*(1-ramp(t,19.77,20.53))
        open_arms=ramp(t,19.8,20.57)*(1-ramp(t,22.65,27.4))
        arch=ramp(t,19.86,20.48)*(1-ramp(t,22,25))
        draw=ramp(t,3.7,8.1)*(1-ramp(t,9.2,13))
        strain=ramp(t,9.2,16.9)*(1-ramp(t,18.3,19.4))
        final=ramp(t,25.8,28)*(1-ramp(t,30.9,32))
        breath=sin(t*2.4)+.32*sin(t*4.8)
        tremble=strain*(sin(28*t)+.4*sin(46*t))
        self.turn("spine",-9*compress+5*arch+breath*.85)
        self.turn("chest",-11*compress+5*arch+1.1*breath+.72*tremble,0,8*draw)
        self.turn("head",-16*ramp(t,1.7,6.7)+11*compress+30*arch+14*ramp(t,23,27)+breath,
                  -9*draw+7*final+1.3*tremble,14*draw-6*final)
        self.turn("beard",10*compress-9*arch+2*sin(4*t)+2*tremble)
        self.turn("hat1",12*compress-13*arch,6*sin(t*3)*charge)
        self.turn("hat2",8*compress-8*arch,8*sin(t*3-.7)*charge)
        grip=ramp(t,6.8,10.8)*(1-ramp(t,22,25.8))
        for tag,side in ((".L",-1),(".R",1)):
            reach=draw if side==-1 else .18*draw
            self.turn("upperarm"+tag,31*compress+26*reach+1.4*tremble-12*open_arms,
                      -side*(22*compress+48*open_arms+7*final),-side*12*open_arms)
            self.turn("forearm"+tag,53*reach+37*compress+54*open_arms,side*(16*reach+27*open_arms))
            self.turn("hand"+tag,8*reach+14*open_arms,side*13*compress)
            for finger in ("index","middle","ring","pinky"):
                self.turn(finger+"1"+tag,0,side*39*grip,-side*16*grip)
                self.turn(finger+"2"+tag,0,side*45*grip,-side*19*grip)
            self.turn("thigh"+tag,19*compress,-side*(4*compress+6*open_arms))
            self.turn("shin"+tag,-31*compress)
        v.actor.update(force=True)
        v.transform(ramp(t,4,24))
        purple=ramp(t,7.4,18.6)
        self.body.set_color_scale(1.64-.64*purple,.62+.38*purple,.24+.76*purple,1)
        for part in ("Mantle","Mantle_Trim"):
            self.unfold(part,ramp(t,9.5,13.8))
        self.unfold("Beard_Clumps",ramp(t,11.5,15.8))
        self.unfold("Horn_L",ramp(t,13.45,18.35))
        self.unfold("Horn_R",ramp(t,13.87,18.73))
        v.eye_material.set_emission(v.eye_emission+Vec4(6,.2,.02,0)*ramp(t,14,19))

    def release(self):
        v=self.visual
        for name in self.controls:
            v.actor.release_joint("modelRoot",name)
        for name,pose in self.original.items():
            v.parts[name].set_transform(pose)
        self.body.clear_color_scale()
        v.transform(1)
        v.reset()
