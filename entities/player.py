from math import copysign, exp, hypot, pi, sin

from panda3d.core import Vec3

from entities.characters import PlayableCharacter


def smooth(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


class Player:
    WALK_SPEED = 2.8
    SPRINT_SPEED = 4.7
    CROUCH_SPEED = 1.55
    LOOK_SENSITIVITY = 0.12
    HEAD_CLEARANCE = 0.10

    def __init__(self, parent, camera, spec, collision):
        spawn = spec["player_spawn"]
        dimensions = spec["player"]
        self.fov = 78
        self.character = PlayableCharacter()
        self.hand = None
        self.flashlight_on = True
        self.collision = collision
        self.rooms = spec["rooms"]
        self.tables = [z for z in spec["hide_zones"] if z["type"] == "hiding_table"]
        self.table = spec["furniture_dimensions"]["hiding_table"]
        self.standing_eye = dimensions["standing_eye_height"]
        self.crouched_eye = dimensions["crouched_eye_height"]
        self.radius = dimensions["capsule_radius"]
        self.eye = self.standing_eye
        self.body = parent.attach_new_node("player")
        self.body.set_pos(*(spawn[axis] for axis in "xyz"))
        self.body.set_h({"north": 0, "east": -90, "south": 180, "west": 90}[spawn["facing"]])
        self.view = self.body.attach_new_node("eye")
        self.view.set_z(self.eye)
        camera.reparent_to(self.view)
        camera.set_pos_hpr(0, 0, 0, 0, 0, 0)
        self.spawn = self.body.get_transform()
        self.reset()

    def reset(self):
        self.body.set_transform(self.spawn)
        self.eye = self.standing_eye
        self.view.set_pos_hpr(0, 0, self.eye, 0, 0, 0)
        self.hp = 2
        self.burst = self.safe_time = 0
        self.snow = False
        self.pocket = None
        self.charge = 1.0
        self.cooldown = self.ghost = self.flash = self.wind = self.toast_time = 0
        self.power_pitch = False
        self.toast = ""
        self.stamina = 1.0
        self.exhausted = False
        self.carrying_gift = False
        self.motion = 0.0
        self.is_hidden = False
        self.step_radius = 0
        self.distance = self.speed = self.pitch = 0
        self.sprinting = self.was_low = self.was_space = self.was_turn = False
        self.slide = self.slide_cd = self.recovery = self.roll = 0
        self.vault = self.vault_cd = self.heave = self.effort = 0
        self.turn = self.turn_cd = self.glance = self.shake = 0
        self.push = (0, 0)
        self.stomp = self.stomp_age = 0
        self.scrape = self.landed = False

    @property
    def crouched(self):
        return self.slide > 0 or self.eye <= self.crouched_eye + 0.025

    def footstep_camera(self, dt):
        if not self.stomp:
            return
        self.stomp_age += dt
        t = self.stomp_age
        # A downward impact, then a smaller rebound. Never move the collision body.
        wave = getattr(self,"shake_gain",1)*self.stomp * exp(-10*t) * (sin(39*t) + .24*sin(76*t))
        self.view.set_z(self.eye - .135*wave)
        self.view.set_p(self.pitch - 9*self.heave - 3.25*wave)
        if t >= .34:
            self.stomp = 0
            self.view.set_z(self.eye)
            self.view.set_p(self.pitch - 9*self.heave)

    def cover(self, hiding):
        zone = hiding.zone_at(self.body.get_pos())
        self.is_hidden = (zone is not None and self.crouched and not self.flashlight_on
                          and (not isinstance(zone, tuple) or self.pocket == zone))

    def look(self, dx, dy):
        self.body.set_h((self.body.get_h() - dx * self.LOOK_SENSITIVITY + 180) % 360 - 180)
        if self.hand is not None:
            self.hand.velocity.x += max(-65, min(65, dx * 0.31))
            self.hand.velocity.y += max(-65, min(65, dy * 0.31))
        pitch = self.pitch - dy * self.LOOK_SENSITIVITY
        self.pitch = max(-85, min(85, pitch))
        self.view.set_p(self.pitch)

    def landing(self, x, y, direction):
        half = self.table["depth"] / 2
        for table in self.tables:
            side = 1 if y > table["y"] else -1
            gap = abs(y - table["y"]) - half
            if (
                abs(x - table["x"]) > self.table["width"] / 2 - self.radius
                or direction.y * side > -0.5
                or not self.radius - 1e-5 <= gap <= 1.2
            ):
                continue
            end = table["y"] - side * (half + self.radius + 0.08)
            if not any(
                r["x"] < x < r["x"] + r["width"] and r["y"] < end < r["y"] + r["depth"]
                for r in self.rooms
            ):
                continue
            # Sweep the whole lane above the top, including both vertical transitions.
            h = self.standing_eye + self.HEAD_CLEARANCE
            if any(self.collision.blocked(x, yy, 0, h + 1.25, self.radius) for yy in (y, end)):
                continue
            if not any(
                self.collision.blocked(x, y + (end - y) * i / 32, 1.15, h + 0.10, self.radius)
                for i in range(33)
            ):
                return end

    def move(self, dt, strafe, forward, *, sprint, crouch, vault=False, turn=False, glance=False):
        x, y, feet = self.body.get_pos()
        sprint_speed = self.SPRINT_SPEED * (1 - self.character.modify_carry_penalty(.12) if self.carrying_gift and not self.wind else 1)
        self.scrape = self.landed = False
        self.slide_cd = max(0, self.slide_cd - dt)
        self.vault_cd = max(0, self.vault_cd - dt)
        self.turn_cd = max(0, self.turn_cd - dt)
        self.recovery = max(0, self.recovery - dt)
        self.effort = max(0, self.effort - dt * 2)
        self.shake = max(0, self.shake - dt)
        if turn and not self.was_turn and self.turn_cd < 1e-8:
            self.turn, self.turn_cd = 0.16, 0.6
        if self.turn:
            before = smooth(self.turn / 0.16)
            self.turn = max(0, self.turn - dt)
            self.body.set_h(
                (self.body.get_h() + 180 * (before - smooth(self.turn / 0.16)) + 180) % 360 - 180
            )
        looking = glance and (strafe or forward or self.slide or self.vault)
        self.glance = min(1, max(0, self.glance + (dt if looking else -dt) / 0.14))
        self.view.set_h(155 * smooth(self.glance))
        movement = Vec3(strafe, forward, 0)
        if movement.length_squared() > 1:
            movement.normalize()
        direction = self.body.get_quat().xform(movement)
        self.push = direction.xy
        if not self.slide and not self.vault and self.eye >= self.standing_eye - 0.025:
            if (
                crouch
                and not self.was_low
                and sprint
                and self.sprinting
                and self.speed >= 0.9 * sprint_speed
                and self.stamina >= 0.22
                and self.slide_cd < 1e-8
            ):
                self.slide, self.slide_cd = 0.62, 1.4
                self.roll = -5.5 if strafe >= 0 else 5.5
                self.stamina -= 0.22
                self.scrape = True
                self.effort = 1
            elif vault and not self.was_space and self.vault_cd < 1e-8 and self.stamina >= 0.18:
                end = self.landing(x, y, direction)
                if end is not None:
                    self.start_y, self.end_y = y, end
                    self.vault, self.vault_cd = self.character.vault_duration, 1
                    self.stamina -= 0.18
                    self.effort = 1
        self.was_low, self.was_space, self.was_turn = crouch, vault, turn
        self.sprinting = False
        self.step_radius = 0
        self.heave = 0
        if self.vault:
            self.vault = max(0, self.vault - dt)
            t = 1 - self.vault / self.character.vault_duration
            self.heave = sin(pi * t)
            ny = self.start_y + (self.end_y - self.start_y) * smooth((t - 0.21) / 0.58)
            nx = x
            feet = 1.15 * smooth(min(t, 1 - t) / 0.21) + 0.10 * self.heave
            if self.vault < 1e-8:
                self.vault = feet = self.heave = 0
                self.landed = True
        elif self.slide:
            a = self.slide / 0.62
            self.slide = max(0, self.slide - dt)
            b = self.slide / 0.62
            travel = self.SPRINT_SPEED * 0.62 * (0.32 * (a - b) + 1.03 * (a**3 - b**3) / 3)
            self.eye = max(0.68, self.eye - 13 * dt)
            nx, ny = self.collision.slide(
                x,
                y,
                0,
                self.momentum.x * travel,
                self.momentum.y * travel,
                self.crouched_eye + self.HEAD_CLEARANCE,
                self.radius,
            )
            if self.eye > self.crouched_eye and self.collision.blocked(
                nx, ny, 0, self.eye + self.HEAD_CLEARANCE, self.radius
            ):
                self.eye = self.crouched_eye
            if self.slide < 1e-8:
                self.slide = 0
                self.eye = self.crouched_eye
                if not crouch and not self.collision.blocked(
                    nx, ny, 0, self.standing_eye + self.HEAD_CLEARANCE, self.radius
                ):
                    self.recovery = 0.25
        else:
            if self.eye < self.standing_eye and not crouch:
                crouch = self.collision.blocked(
                    x, y, feet, self.standing_eye + self.HEAD_CLEARANCE, self.radius
                )
            target = self.crouched_eye if crouch else self.standing_eye
            delta = target - self.eye
            self.eye += copysign(min(abs(delta), 4.6 * dt), delta)
            lowered = crouch or self.eye < self.standing_eye - 0.025
            self.sprinting = bool(
                sprint
                and movement.length_squared()
                and not lowered
                and not self.exhausted
                and self.stamina > 0
                and not self.recovery
            )
            speed = (
                self.CROUCH_SPEED * (1.15 if self.ghost else 1)
                if lowered
                else sprint_speed
                if self.sprinting
                else self.WALK_SPEED
            )
            if self.wind > 5.15 and forward > 0:
                speed *= 1 + .35 * (self.wind - 5.15) / .85
            if self.snow:
                speed *= .83
            if self.recovery:
                speed *= 0.78
            if self.burst > 0:
                speed *= 1.42
            nx, ny = self.collision.slide(
                x,
                y,
                feet,
                direction.x * speed * dt,
                direction.y * speed * dt,
                self.eye + self.HEAD_CLEARANCE,
                self.radius,
            )
            self.step_radius = 0 if lowered else 10 if self.sprinting else 3
            if self.sprinting and hypot(nx - x, ny - y) > 1e-5:
                self.momentum = Vec3(nx - x, ny - y, 0).normalized()
                self.stamina = max(0, self.stamina - 0.30 * dt)
                self.exhausted = self.stamina == 0
            else:
                self.stamina = min(1, self.stamina + 0.22 * dt * self.character.stamina_regen_multiplier)
                if self.stamina >= 0.25:
                    self.exhausted = False
        self.body.set_pos(nx, ny, feet)
        self.view.set_z(self.eye)
        self.view.set_p(self.pitch - 9 * self.heave + getattr(self,"shake_gain",1)*self.shake * 6 * sin(88 * self.shake))
        self.distance = hypot(nx - x, ny - y)
        self.speed = self.distance / dt if dt else 0
        observed = min(1, self.speed / self.SPRINT_SPEED)
        self.motion += (observed - self.motion) * (1 - exp(-12 * dt))
