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

    def sight_range(self, flashlight_on, crouched):
        if flashlight_on:
            return 10.5
        return 3.5 if crouched else 5.5

    def chase_speed(self):
        return 3.35 + 0.68 * sin(13 * self.clock + self.route[0][0])
