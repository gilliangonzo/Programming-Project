from math import copysign, exp, hypot

from panda3d.core import Vec3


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
        self.hand = None
        self.collision = collision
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
        self.stamina = 1.0
        self.exhausted = False
        self.motion = 0.0
        self.is_hidden = False
        self.step_radius = 0
        self.distance = 0

    @property
    def crouched(self):
        return self.eye <= self.crouched_eye + 0.025

    def look(self, dx, dy):
        self.body.set_h((self.body.get_h() - dx * self.LOOK_SENSITIVITY + 180) % 360 - 180)
        if self.hand is not None:
            self.hand.velocity.x += max(-65, min(65, dx * 0.31))
            self.hand.velocity.y += max(-65, min(65, dy * 0.31))
        pitch = self.view.get_p() - dy * self.LOOK_SENSITIVITY
        self.view.set_p(max(-85, min(85, pitch)))

    def move(self, dt, strafe, forward, *, sprint, crouch):
        x, y, feet = self.body.get_pos()
        if self.eye < self.standing_eye and not crouch:
            crouch = self.collision.blocked(
                x, y, feet, self.standing_eye + self.HEAD_CLEARANCE, self.radius
            )
        target_eye = self.crouched_eye if crouch else self.standing_eye
        delta = target_eye - self.eye
        proposed = self.eye + copysign(min(abs(delta), 4.6 * dt), delta)
        self.eye = proposed
        self.view.set_z(proposed)

        lowered = crouch or self.eye < self.standing_eye - 0.025
        movement = Vec3(strafe, forward, 0)
        if movement.length_squared() > 1:
            movement.normalize()
        sprinting = sprint and not lowered and not self.exhausted and self.stamina > 0
        speed = (
            self.CROUCH_SPEED if lowered else self.SPRINT_SPEED if sprinting else self.WALK_SPEED
        )
        if self.burst > 0:
            speed *= 1.42
        direction = self.body.get_quat().xform(movement)
        nx, ny = self.collision.slide(
            x,
            y,
            feet,
            direction.x * speed * dt,
            direction.y * speed * dt,
            self.eye + self.HEAD_CLEARANCE,
            self.radius,
        )
        self.body.set_pos(nx, ny, feet)
        distance = hypot(nx - x, ny - y)
        self.distance = distance
        self.step_radius = 0 if lowered else 10 if sprinting else 3
        if sprinting and distance > 0.00001:
            self.stamina = max(0, self.stamina - 0.30 * dt)
            self.exhausted = self.stamina == 0
        else:
            self.stamina = min(1, self.stamina + 0.22 * dt)
            if self.stamina >= 0.25:
                self.exhausted = False
        self.sprinting = sprinting
        observed = min(1, distance / (self.SPRINT_SPEED * dt)) if dt else 0
        self.motion += (observed - self.motion) * (1 - exp(-12 * dt))
