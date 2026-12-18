"""The front-door escape runs on its own clock after the round is scored."""

from math import atan2, degrees, sin

from panda3d.core import PointLight, Vec3, Vec4

from entities.player import smooth


class Escape:
    DURATION = 8.5

    def __init__(self, game):
        self.game = game
        self.stage = None

    def start(self):
        g = self.game
        floor = g.floor
        leaf = floor.exit_panel
        door = next(d for d in floor.spec["doorways"] if d.get("starts_locked"))
        room = next(room for room in floor.spec["rooms"] if room["id"] == door["connects"][0])
        center = leaf.get_pos(floor.root)
        axis = int(door["orientation"] != "north-south")
        inward = 1 if room["xy"[axis]] >= center[axis] else -1
        out = Vec3(0, 0, 0)
        out[axis] = -inward
        heading = -degrees(atan2(out.x, out.y))
        self.elapsed = 0
        self.start_pos = g.camera.get_pos(floor.root)
        self.start_hpr = g.camera.get_hpr(floor.root)
        self.start_fov = g.camLens.get_hfov()
        self.threshold = center + Vec3(0, 0, 1.51)
        self.out, self.heading = out, heading
        self.closed_pose = leaf.get_transform()
        self.stage = g.render.attach_new_node("escape-stage")
        self.stage.set_pos(center)
        self.stage.set_h(heading)
        self.hinge = self.stage.attach_new_node("front-door-hinge")
        self.hinge.set_x(-floor.spec["doorway_size"]["width"] * .47)
        leaf.wrt_reparent_to(self.hinge)
        leaf.show()
        self.cold_light = self.stage.attach_new_node(PointLight("porch light"))
        self.cold_light.set_pos(.35, .14, 2.22)
        self.cold_light.node().set_attenuation((1, .65, 1.1))
        self.visible = not g.round.yob.node.is_hidden()
        self.pose = g.round.yob.node.get_transform()
        self.guest = g.player.character.load_or_build_model(g.loader)
        self.guest.reparent_to(g.yard.root)
        self.guest.set_h(-90)
        g.camLens.set_far(58)
        g.lighting.reserve(1)
        g.floor.exit_panel.set_light(self.cold_light,5)
        g.round.audio.stop("exit_alarm")

        self.exterior = False
        self.fog_color = Vec4(g.lighting.fog.get_color())
        self.fog_density = g.lighting.fog.get_exp_density()
        if g.round.yob.visual:
            g.round.yob.visual.freeze(True)
        g.round.audio.stop("heartbeat")
        g.round.audio.stop("ambience_drone")
        g.round.audio.play("night_wind", volume=.55)
        g.transition("ESCAPING")
        self.update(0)

    def update(self, dt):
        g = self.game
        self.elapsed += dt
        t = self.elapsed
        if t >= self.DURATION - 1e-8:
            self.stop()
            g.enter_yard()
            return
        opening = smooth((t-.38)/1.79)
        self.hinge.set_h(107*opening)
        self.cold_light.node().set_color((.8*opening,1.32*opening,2.2*opening,1))
        align = smooth(t/.57)
        forward = smooth((t-1.25)/2.85)
        pull = smooth((t-3.5)/2.35)
        turn = smooth((t-4.74)/1.61) - smooth((t-7.35)/1.15)
        approach = self.threshold - self.out*1.45
        position = self.start_pos+(approach-self.start_pos)*align+self.out*(6*forward+5*pull)
        position.z += 1.75*pull
        position += (Vec3(4,2,1.65)-position)*smooth((t-7.29)/1.21)
        heading,pitch,roll = self.start_hpr
        delta = (self.heading-heading+180)%360-180
        gate_shot = 2.96 <= t < 5.18
        if t >= 1.96 and not self.exterior:
            self.exterior = True
            g.house.root.hide()
            g.lighting.dust.hide()
            g.yard.root.reparent_to(g.render)
            g.round.yob.node.reparent_to(g.yard.root)
        g.camera.set_pos(g.render, position)
        g.camera.set_hpr(g.render, heading+delta*align-180*turn,pitch*(1-align)-9*turn,roll*(1-align))
        zoom = smooth((t-2.43)/1.23)-smooth((t-4.4)/1.16)
        g.camLens.set_fov(self.start_fov-zoom*(self.start_fov-21))
        if gate_shot:
            g.camera.set_pos_hpr(g.render,-24.5-(t-2.96)*1.1,2,1.64,90,-2,0)
            g.camLens.set_fov(35)
        self.guest.set_pos(8.9-4.9*forward,2,0)
        self.guest.show() if .2<turn and t<7.43 else self.guest.hide()
        g.yard.fog.set_exp_density(.036-.02*zoom)
        if t>2.6 and (t>3.4 or sin(t*34)>0):
            g.yard.power.show()
        else:
            g.yard.power.hide()
        if t-dt<6.3<=t:
            g.round.audio.play("door_break")
            g.round.audio.play("yob_jingle")
        boss=g.round.yob.node
        if t>6.24:
            boss.show()
            boss.set_pos_hpr(8.9-2.3*smooth((t-6.24)/1.3),2,0,90,0,0)
        else:
            boss.hide()
        g.yard.snow.set_pos(g.camera.get_pos(g.render).x,2,0)
        g.yard.update(t)
        g.menus.veil.set_color(0,0,0,max(0,1-min(abs(t-2.96),abs(t-5.18))/.24))
        guest=g.player.character
        line = f"{guest.name}, {guest.role}. The house let us out. The estate didn't."
        if t>3.2:
            line = "The gate is chained. Find the shed crank and power the generator."
        g.menus.caption(line, smooth(t/.38)*(1-smooth((t-7.82)/.68)))

    def stop(self):
        if not self.stage:
            return
        g = self.game
        g.house.root.show()
        leaf = g.floor.exit_panel
        leaf.reparent_to(g.floor.root)
        leaf.set_transform(self.closed_pose)
        leaf.hide()
        g.round.yob.node.reparent_to(g.floor.root)
        g.round.yob.node.set_transform(self.pose)
        if not self.visible:
            g.round.yob.node.hide()
        leaf.clear_light(self.cold_light)
        g.lighting.reserve(0)
        self.guest.remove_node()
        g.yard.power.hide()
        g.yard.fog.set_exp_density(.036)
        g.yard.root.detach_node()
        self.stage.remove_node()
        self.stage = self.hinge = self.cold_light = None
        g.lighting.fog.set_color(self.fog_color)
        g.lighting.fog.set_exp_density(self.fog_density)
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)
