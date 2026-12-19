"""Floor-mounted scene props and fixed security camera for a failed run."""
from math import atan2, cos, degrees, pi, sin
from panda3d.core import PointLight, Shader, Vec3, TextNode, Mat4, NodePath, Vec4
from entities.player import smooth
from systems.navigation import clear_view
from graphics.geometry import rod
from world.hardware import STEEL, ON
from ui.hud import card

NIGHT = """
#version 120
uniform sampler2D tex;
uniform float exposure;
uniform float feedTime;
uniform float interference;
varying vec2 v_texcoord;
float noise(vec2 v) {return fract(sin(dot(v,vec2(73.7,39.3)))*4235.481);}
void main(){
    vec2 uv=v_texcoord-.5;
    float r=dot(uv,uv);
    vec2 p=.5+uv*(.935+.25*r);
    float frame=floor(feedTime*12.);
    vec2 px=vec2(720.,404.);
    float band=noise(vec2(floor(p.y*32.),frame));
    p.x+=(band-.5)*(.0015+.22*interference);
    p=(floor(p*px)+.5)/px;
    vec3 raw=max(texture2D(tex,p).rgb*exposure,vec3(0.));
    float l=dot(raw,vec3(.26,.63,.11));
    l=sqrt(l/(l+.22));
    float grain=noise(p*px+frame);
    float block=noise(floor(p*vec2(80.,45.))+frame);
    l=floor(l*35.+block)/35.+(grain-.5)*.085;
    l*=.965+.035*cos(p.y*1269.);
    l*=1.-smoothstep(.12,.56,r)*.91;
    l=mix(l,grain*.88,interference);
    gl_FragColor=vec4(vec3(.77,1.,.89)*l+vec3(.009,.026,.031),1.);
}
"""


def route(g, start):
    """Score walkable runs and overhead sight lines together, including closed doors."""
    world = g.floor.collision
    bounds = [b for b in world.bounds if abs(b.center[0]-start.x)<7+b.size[0]/2
              and abs(b.center[1]-start.y)<7+b.size[1]/2]
    if g.level==1:
        from world.collision import Bounds
        bounds.extend(Bounds((x,y,2.94),(.84,.84,1.18))
                      for x,y in g.floor.spec["lights"].values())
    best = -100
    height = (3.08,2.79 if start.x>1 else 4.08,2.85)[g.level-1]
    for i in range(12):
        angle = i*pi/6
        direction = Vec3(cos(angle),sin(angle),0)
        length = 0
        for step in range(1,12):
            q = start + direction*(step*.25)
            if world.blocked(q.x,q.y,0,2,.56):
                break
            length = step*.25
        for side in (-1,1):
            ray = direction*.7 + Vec3(-direction.y,direction.x,0)*(.715*side)
            for reach in (3.7,2.35,1.22,.42):
                cam = start + ray*reach + Vec3(0,0,height)
                end = start + direction*length
                if not all(clear_view(bounds,cam,q+Vec3(0,0,z))
                           for q,z in ((start,1.2),(start,.29),(end,1.54))):
                    continue
                if g.level==2 and cam.x>5.12:
                    continue
                score = reach + length*1.45 - .15*abs(cam.y-start.y)
                if score>best:
                    best = score
                    result = direction,length,cam
                break
    return result if best>=0 else (Vec3(0,1,0),0,start+Vec3(.12,.12,2.7))


class Surveillance:
    def __init__(self,g,variant):
        self.game = g
        self.variant = variant
        self.t = -1
        self.dark = g.round.basement
        self.hero = g.player.character.name
        self.santa = g.round.yob
        self.boss = self.santa.node
        self.pose = self.boss.get_transform()
        self.hidden = self.boss.is_hidden()
        self.start = Vec3(*g.player.body.get_pos().xy,0)
        self.direction,self.length,self.eye = route(g,self.start)
        self.heading = degrees(atan2(-self.direction.x,self.direction.y))
        self.boss.show()
        self.others = [e.node for e in g.round.active if e is not self.santa and not e.node.is_hidden()]
        for node in self.others:
            node.hide()
        self.props = g.floor.root.attach_new_node("evidence")
        self.torch = self.props.attach_new_node("dropped flashlight")
        rod(self.torch,(0,0,0),(0,.23,0),.032,STEEL)
        rod(self.torch,(0,.21,0),(0,.3,0),.052,STEEL)
        rod(self.torch,(0,.3,0),(0,.306,0),.047,ON)
        self.torch.set_pos(self.start-self.direction*.32+Vec3(0,0,.052))
        self.torch.set_h(self.heading-48)
        self.light = self.torch.attach_new_node(PointLight("spilled light"))
        self.light.set_pos(0,.53,.14)
        self.light.node().set_attenuation((1,1,6))
        self.light.node().set_color((4.1,5.2,6.8,1))
        self.ir = self.props.attach_new_node(PointLight("IR emitter"))
        self.ir.set_pos(self.eye)
        self.ir.node().set_color((6,6,6,1))
        self.ir.node().set_attenuation((1,.24,.17))
        g.floor.root.set_light(self.light,8)
        g.floor.root.set_light(self.ir,8)
        g.camera.set_pos(g.render,self.eye)
        g.camera.look_at(g.render,self.start+self.direction*self.length*.57+Vec3(0,0,.8))
        g.camLens.set_fov(85 if (self.eye-self.start).length()>4 else 96)
        self.quad = g.lighting.pipeline._post_process_quad
        self.original = self.quad.get_shader()
        self.quad.set_shader(Shader.make(Shader.SL_GLSL,self.original.get_text(Shader.ST_vertex),NIGHT))
        self.overlay = g.aspect2d.attach_new_node("security monitor")
        self.overlay.set_bin("fixed",42)
        self.overlay.set_depth_test(False)
        self.overlay.set_depth_write(False)
        x = g.get_aspect_ratio()-.105
        room = (g.floor.room_at(tuple(self.start.xy)) or "corridor").replace("_"," ").upper()
        prefix = ("","YARD ","B1 ")[g.level-1]
        cam = (g.level-1)*20+1+sum(map(ord,room))%19
        label = g.menus.text
        self.dot = card(self.overlay,"status",(-x,-x+.034,.834,.868),(.94,.09,.09,1))
        label(self.overlay,"REC",.061-x,.828,.064,(1,.32,.31,1))
        label(self.overlay,f"CAM {cam:02}   /   {prefix}{room}",x,.828,.061,(.86,1,.96,1),align=TextNode.A_right)
        label(self.overlay,"12/25/2024   •   IR", -x,-.877,.055,(.86,1,.96,1))
        self.clock = label(self.overlay,"",x,-.877,.055,(.86,1,.96,1),align=TextNode.A_right)
        self.lost = label(self.overlay,"SIGNAL LOST",0,0,.091,(1,1,1,1),align=TextNode.A_center)
        self.lost.hide()
        self.joints = {}
        v = self.santa.visual
        if v and v.actor:
            v.reset()
            for name in ("head","spine","upperarm.L","upperarm.R","forearm.L","forearm.R",
                         "thigh.L","thigh.R","shin.L","shin.R","foot.L","foot.R"):
                joint = v.actor.get_part_bundle("modelRoot").find_child(name)
                if joint:
                    self.joints[name] = joint,NodePath(name)
        self.update(0)

    def animate(self,t,lift,walk,look,yaw):
        v = self.santa.visual
        if v and v.actor:
            for name in self.joints:
                v.actor.release_joint("modelRoot",name)
            state = "walk" if walk else "idle"
            clip = v.clips[state]
            v.update(.083,state,t*7,t,1,1)
            if clip:
                v.actor.pose(clip,int((t*.79%1)*v.actor.get_num_frames(clip)))
            v.actor.update(force=True)
            crouch = (1-lift)*smooth(t/.59)
            # Fold the legs in opposite directions to keep the boots planted.
            bend = 56*crouch
            v.motion.set_z(-.79*(1-cos(bend*pi/180))*(1.15 if self.dark else 1))
            for name,(joint,control) in self.joints.items():
                rot = Mat4.rotate_mat
                if name == "head":
                    delta = rot(yaw*look,Vec3(0,0,1))*rot(look*34,Vec3(1,0,0))
                    delta *= rot((18 if self.dark else -9)*look,Vec3(0,1,0))
                elif name == "spine":
                    delta = rot(-51*crouch-6,Vec3(1,0,0))
                elif name.startswith(("thigh","foot")):
                    delta = rot(bend,Vec3(1,0,0))
                elif name.startswith("shin"):
                    delta = rot(-2*bend,Vec3(1,0,0))
                elif name.startswith("forearm"):
                    delta = rot(24*lift,Vec3(1,0,0))
                else:
                    sign = 1 if name.endswith(".L") else -1
                    delta = rot(39+lift*16,Vec3(1,0,0))*rot(-sign*11,Vec3(0,0,1))
                mat = Mat4()
                joint.get_net_transform(mat)
                mat.set_row(3,(0,0,0,1))
                inv = Mat4(mat)
                inv.invert_in_place()
                control.set_mat(mat*delta*inv*joint.get_value())
                v.actor.control_joint(control,"modelRoot",name)
            v.actor.update(force=True)
            if v.eyes:
                v.eye_material.set_emission(v.eye_emission+Vec4(6,2,1,0)*look)

    def update(self,elapsed):
        g = self.game
        t = int(elapsed*12)/12
        if self.t == t:
            return
        for beat,name,gain in ((0,"signal",.45),(.58,"cloth",.72),(1.52,"pant",.5),
                               (2.44,"heavy_boot",.61),(3.12,"heavy_boot",.57),(3.83,"heavy_boot",.51),
                               (4.57,"heavy_boot",.42),(5.29,"rattle",.22),(6.42,"snarl" if self.dark else "pant",.38),
                               (8.05,"signal",.69)):
            if self.t<beat<=t:
                g.round.audio.play(name,volume=gain)
        self.t = t
        self.quad.set_shader_input("feedTime",float(t))
        self.quad.set_shader_input("interference",float(max(1-smooth(t/.43),smooth((t-8)/.42))))
        self.clock.node().set_text(f"03:17:{42+int(t):02}   /   12 FPS")
        self.dot.show() if t%1<.69 else self.dot.hide()
        if t>=8.25:
            self.lost.show()
        lift = smooth((t-.59)/1.57)
        walk = 2.16<t<5.06 and self.length>.1
        travel = smooth((t-2.15)/2.94)
        pos = self.start + self.direction*(self.length*travel)
        look = smooth((t-5.12)/1.43)
        if self.dark:
            look = .33*smooth((t-4.95)/.66)+.67*smooth((t-6.03)/.19)
        diff = self.eye-pos
        yaw = (degrees(atan2(-diff.x,diff.y))-self.heading+180)%360-180
        advance = smooth((t-6.88)/.99) if self.variant==2 or self.dark else 0
        step = Vec3(diff.x,diff.y,0).normalized()*.66*advance
        if not g.floor.collision.blocked(pos.x+step.x,pos.y+step.y,0,2,.49):
            pos += step
        body = smooth((t-5.47)/1.39)*.76
        self.boss.set_pos_hpr(pos,Vec3(self.heading+yaw*body,0,0))
        self.animate(t,lift,walk or 0<advance<1,look,yaw*(1-body))
        # Pivot the captive around the hips, so the head and legs follow the lift.
        model = g.cast.pose(self.hero,self.boss,(0,0,0),180,t,0,0,10*sin(t*5),0)
        rig = g.cast.parts[self.hero]
        weight = .038*sin(9.4*t) if walk else .009*sin(4*t)
        side = -1 if self.variant==1 else 1
        struggle = (1-smooth((t-2)/2))*sin(t*12)
        model.set_hpr(180+4*struggle,3*struggle,side*(89-9*lift+3*sin(6*t)))
        anchor = Vec3(.04*side,.62-.18*lift,.21+(.94+.19*self.dark)*lift+weight)
        model.set_pos(anchor-model.get_quat().xform(Vec3(0,0,.79)))
        if rig.doll:
            rig.head.set_r(side*18*lift)
            for i,(arm,elbow,leg,knee,boot) in rig.limbs.items():
                arm.set_r(-side*(68+12*sin(6*t+i))*lift)
                elbow.set_p(-21+9*sin(t*5+i))
                leg.set_r(-side*(28+6*sin(t*7+i))*lift)
                knee.set_p(20*lift + (13+12*struggle)*(1-lift))
        self.light.node().set_color(Vec4(4,5,7,1)*(.84+.16*sin(19*t)))

    def stop(self):
        g = self.game
        for name in self.joints:
            self.santa.visual.actor.release_joint("modelRoot",name)
        if self.santa.visual:
            self.santa.visual.reset()
        g.cast.clear()
        self.boss.set_transform(self.pose)
        if self.hidden:
            self.boss.hide()
        for node in self.others:
            node.show()
        self.overlay.remove_node()
        g.floor.root.clear_light(self.light)
        g.floor.root.clear_light(self.ir)
        self.props.remove_node()
        self.quad.set_shader(self.original)
        for name in ("feedTime","interference"):
            self.quad.clear_shader_input(name)
