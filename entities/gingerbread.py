from math import cos, radians, sin

from entities.yob import Enemy


class Gingerbread(Enemy):
    kind = "gingerbread_henchman"
    hearing, walk, stride = 0.53, 1.45, 0.4
    eye_height = 0.75
    cone_limit = cos(radians(50))
    reaction = 0.55
    breach_time = 4.0
    task_buffer = 1.35
    sound = "gingerbread_step"
    ALARM_PAUSE = 0.6
    on_alarm = None

    def reset(self):
        super().reset()
        self.alarm_pause = self.alarm_cooldown = 0

    def react_to_sighting(self, dt, noticed, point, audio):
        self.alarm_cooldown = max(0, self.alarm_cooldown - dt)
        if self.alarm_pause:
            self.alarm_pause = max(0, self.alarm_pause - dt)
            if self.alarm_pause > 1e-8:
                return True
            self.alarm_pause = 0
            self.state = "INVESTIGATE"
        if noticed and not self.alarm_cooldown:
            self.alarm_pause, self.alarm_cooldown = self.ALARM_PAUSE, 10
            self.state, self.target = "ALARM", point
            self.node.look_at(*point, 0)
            audio.play("gingerbread_screech", self.node)
            if self.on_alarm:
                self.on_alarm(self.node.get_pos(), point)
            return True
        return False

    def shock(self):
        super().shock()
        self.alarm_pause = 0

    def sight_range(self, flashlight_on, crouched):
        if flashlight_on:
            return 10.5
        return 3.5 if crouched else 5.5

    def chase_speed(self):
        return 3.35 + 0.68 * sin(13 * self.clock + self.route[0][0])
