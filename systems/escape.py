"""The front-door escape runs on its own clock after the round is scored."""

from math import atan2, degrees, exp, sin

from panda3d.core import PointLight, Vec3, Vec4

from entities.player import smooth
from graphics.cinema import handheld
from graphics.atmosphere import soft_card
from ui.hud import card


class Escape:
    DURATION = 25
    BEATS = (
        (.41,"door_creak",.8), (3.24,"snow_step",.46), (3.64,"snow_step",.5),
        (4.04,"snow_step",.43), (4.48,"door_slam",.94), (5.76,"paper_call",.65),
        (8.65,"yob_jingle",.36), (9.64,"heavy_boot",.48), (10.39,"heavy_boot",.59),
        (11.14,"heavy_boot",.68), (11.89,"heavy_boot",.83), (12.64,"heavy_boot",.95),
        (13.68,"vault_thud",.93), (14.78,"door_break",.98), (15.04,"steam_vent",.42),
        (16.32,"yob_jingle",.56), (17.38,"heavy_boot",.95), (17.4,"snow_step",.62),
        (18.1,"door_slam",.68), (19.93,"yob_growl",.73), (21.62,"paper_call",.57),
    )
    LINES = (
        (0, "I held my breath, waiting for him to hit the door."),
        (4.48, "Instead, the intercom crackled."),
        (6.1, '"We made it. Come to the north gate."'),
        (9.46, "I knew that voice. I had heard those exact words before."),
        (13, "Then I felt his boots beneath the snow."),
        (16.28, "The coal tunnel. It ran all the way from the cellar."),
        (19.04, 'Santa: "One more for the lift. I saved your place."'),
        (21.6, "The gate was my only lead. I had to find the others."),
    )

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
        self.hero = g.player.character.name
        self.guest = g.cast.models[self.hero]
        g.camLens.set_far(58)
        g.lighting.reserve(1)
        g.floor.exit_panel.set_light(self.cold_light,5)
        g.round.audio.stop("exit_alarm")

        self.exterior = False
        self.fx = g.yard.root.attach_new_node("passage")
        self.caption_pose = g.menus.objective.get_transform()
        g.menus.objective.set_scale(.064)
        g.menus.objective.set_z(-.914)
        g.menus.strip.hide()
        self.flakes = []
        for i in range(48):
            flake = soft_card(self.fx, "near snow", (.82,.89,1,.62), unlit=True)
            flake.set_billboard_point_eye()
            self.flakes.append(flake)
        self.plumes = []
        for i in range(22):
            mist = soft_card(self.fx, "loose snow", (.64,.77,1,.44), unlit=True)
            mist.set_billboard_point_eye()
            self.plumes.append(mist)
        self.fire = self.fx.attach_new_node(PointLight("cellar glow"))
        self.fire.node().set_attenuation((1,.42,.85))
        self.fire.set_pos(g.yard.hatch.get_pos()+Vec3(.52,0,.54))
        g.yard.root.set_light(self.fire,5)
        self.matte = g.render2d.attach_new_node("scope")
        self.matte.set_bin("fixed", 7)
        for a,b in ((.81,1),(-1,-.81)):
            card(self.matte, "matte", (-1,1,a,b), (0,0,0,1))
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
        for beat, sound, gain in self.BEATS:
            if t-dt < beat <= t:
                g.round.audio.play(sound, volume=gain)
        opening = smooth((t-.38)/1.79) - smooth((t-4.14)/.34)
        self.hinge.set_h(107*opening)
        self.cold_light.node().set_color((.8*opening,1.32*opening,2.2*opening,1))
        if t >= 1.96 and not self.exterior:
            self.exterior = True
            g.house.root.hide()
            g.lighting.dust.hide()
            g.yard.root.reparent_to(g.render)
            g.round.yob.node.reparent_to(g.yard.root)
        self.blocking(t, dt)
        self.shot(t)
        handheld(g,t,.85 if t<5 else .18,mix=smooth(t/.7)*(1-smooth((t-23)/2)))
        eye = g.camera.get_pos(g.render)
        # Keep the foreground flakes in the lens on long and wide shots alike.
        for i, flake in enumerate(self.flakes):
            depth = .54 + (i * .479) % 3
            width = depth * g.camLens.get_film_size().x / g.camLens.get_focal_length()
            drift = (i*.349 + .036*sin(i+t*2) + .038*t) % 1 - .5
            fall = (i*.578 - t*(.085+.033*(i%7))) % .6 - .3
            flake.set_pos(g.camera, drift*width, depth, fall*width)
            flake.set_scale(width * (.003 + .002*(i%4)))
        g.yard.snow.set_pos(eye.x,eye.y,0)
        g.yard.fog.set_exp_density(.025)
        g.yard.update(t)
        if t > 4.6 and (t > 5.3 or sin(t*34)>0):
            g.yard.power.show()
        else:
            g.yard.power.hide()
        fade = min(abs(t-cut) for cut in (2.96, 6.1, 9.46, 13, 21.6))
        g.menus.veil.set_color(0,0,0,1-smooth(fade/.16))
        start, line = next(pair for pair in reversed(self.LINES) if t >= pair[0])
        g.menus.caption(line, smooth((t-start)/.21)*(1-smooth((t-24.42)/.58)))
        self.matte.set_sz(1+.26*(1-smooth(t/.65)+smooth((t-24.1)/.9)))

    def blocking(self, t, dt):
        g = self.game
        run = smooth((t-2.32)/2.04)
        turn = smooth((t-4.04)/.61)
        g.cast.pose(self.hero,g.yard.root,(7.95-3.95*run,2,0),-90+137*smooth((t-4.35)/.94),
                    run*2.8,1-smooth((t-4)/.41),turn=37*turn,lean=7*(1-run))
        self.guest.show() if 2.96 <= t < 6.1 else self.guest.hide()

        hatch = g.yard.hatch.get_pos()
        open_lid = smooth((t-14.78)/.48)-smooth((t-17.72)/.38)
        for lid, side in g.yard.lids:
            rattle = 6*sin(31*t)*smooth((t-13.68)/.08)*(1-smooth((t-13.77)/.52))
            lid.set_p(-side*(105*open_lid+abs(rattle)))
        glow = open_lid*(1+.12*sin(21*t))+.28*smooth((t-17.2)/.71)*(1-smooth((t-20.3)/1.3))
        self.fire.node().set_color((5*glow,1.33*glow,.23*glow,1))
        for i, mist in enumerate(self.plumes):
            trail = i < 10
            age = t-(9.64+i*.375 if trail else 14.78+(i%4)*.075)
            if not 0 <= age < 1.55:
                mist.hide()
                continue
            mist.show()
            base = Vec3(-2-2.85*i, 6.75+.04*i, 0) if trail else hatch
            mist.set_pos(base+Vec3(age*sin(i*7), age*sin(i*2), (.65 if trail else .76)*age))
            mist.set_scale(.24+age*(.93 if trail else 1.4))
            mist.set_alpha_scale(1-smooth(age/1.55))

        boss = g.round.yob
        if t < 15:
            boss.node.hide()
            return
        boss.node.show()
        rise = smooth((t-15)/1.88)
        step = smooth((t-16.63)/.97)
        boss.node.set_pos(hatch+Vec3(.92*step,0,-2.05*(1-rise)+.066*sin(step*3.14159)))
        boss.node.set_hpr(-78-52*smooth((t-18.24)/1.72)+28*smooth((t-20.14)/.85),
                          -19*(1-rise), 3*sin(step*6.28))
        if boss.visual:
            boss.visual.freeze(False)
            state = "walk" if 15.22 < t < 17.61 else "idle"
            boss.visual.update(dt,state,step*6.28,t,1.12,boss.visual.reference_speed(state,boss.stride))
            if boss.visual.eyes:
                glare = smooth((t-19.2)/.72)*(1-smooth((t-21.25)/.35))
                boss.visual.eye_material.set_emission(
                    boss.visual.eye_emission + Vec4(3.6,.04,.016,0)*glare)

    def shot(self, t):
        g = self.game
        cam = g.camera
        if t < 2.96:
            align = smooth(t/.57)
            position = self.start_pos + (self.threshold-self.out*1.45-self.start_pos)*align
            cam.set_pos(g.render, position+self.out*(6*smooth((t-1.25)/2.85)))
            h,p,r = self.start_hpr
            cam.set_hpr(g.render,h+((self.heading-h+180)%360-180)*align,p*(1-align),r*(1-align))
            g.camLens.set_fov(self.start_fov)
            return
        if t < 6.1:
            dolly = smooth((t-2.96)/3.14)
            eye = Vec3(1.15+dolly, .55-.52*dolly, .76+.55*dolly)
            aim = self.guest.get_pos()+Vec3(0,0,1.09+.14*dolly)
            fov = 46
        elif t < 9.46:
            u = smooth((t-6.1)/3.36)
            eye = Vec3(-25.3-u*5.4,1.24+u,1.06+.78*u)
            aim = Vec3(-33,2,1.54)
            fov = 49-14*u
        elif t < 13:
            u = smooth((t-9.46)/3.54)
            eye = Vec3(3.1-26.9*u,8.65+.56*u,.68+.68*u)
            aim = Vec3(eye.x-3.36,6.78+.44*u,.23)
            fov = 72
        elif t < 18.46:
            u = smooth((t-13)/5.46)
            eye = g.yard.hatch.get_pos()+Vec3(3.62+.77*u,-1.64+2.25*u,1.58-1.09*u)
            aim = g.yard.hatch.get_pos()+Vec3(.75*u,0,.08+1.02*smooth((t-15.2)/1.93))
            fov = 57
        elif t < 21.6:
            u = smooth((t-18.46)/3.14)
            eye = g.round.yob.node.get_pos()+Vec3(2.19-.91*u,-.94+.63*u,1.23+.24*u)
            aim = g.round.yob.node.get_pos()+Vec3(0,0,1.54)
            fov = 39-6*u
        else:
            u = smooth((t-21.6)/3.4)
            eye = Vec3(-22+26*u,5.76-3.76*u,1.63+4.1*sin(3.14159*u)+.02*u)
            aim = Vec3(-27,7-5*u,1.23+.42*u)
            fov = 44+(self.start_fov-44)*u
        kick = sum(gain*exp(-9*(t-beat))*sin(38*(t-beat))
                   for beat,sound,gain in self.BEATS if sound in ("heavy_boot","door_break","door_slam")
                   and 0 <= t-beat < .45)
        eye.z -= .106*kick
        cam.set_pos(g.render,eye)
        cam.look_at(g.render,aim)
        g.camLens.set_fov(fov)

    def stop(self):
        if not self.stage:
            return
        g = self.game
        g.house.root.show()
        leaf = g.floor.exit_panel
        leaf.reparent_to(g.floor.root)
        leaf.set_transform(self.closed_pose)
        leaf.show()
        g.round.yob.node.reparent_to(g.floor.root)
        g.round.yob.node.set_transform(self.pose)
        if not self.visible:
            g.round.yob.node.hide()
        leaf.clear_light(self.cold_light)
        g.lighting.reserve(0)
        self.matte.remove_node()
        g.menus.objective.set_transform(self.caption_pose)
        g.menus.strip.show()
        self.flakes.clear()
        visual = g.round.yob.visual
        if visual and visual.eyes:
            visual.eye_material.set_emission(visual.eye_emission)
        g.yard.root.clear_light(self.fire)
        self.fx.remove_node()
        for lid, side in g.yard.lids:
            lid.set_p(0)
        self.plumes = self.fx = self.fire = self.matte = None
        self.guest.clear_color_scale()
        self.guest.clear_transparency()
        self.guest.detach_node()
        g.yard.power.hide()
        g.yard.fog.set_exp_density(.036)
        g.yard.root.detach_node()
        self.stage.remove_node()
        self.stage = self.hinge = self.cold_light = None
        g.lighting.fog.set_color(self.fog_color)
        g.lighting.fog.set_exp_density(self.fog_density)
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)
