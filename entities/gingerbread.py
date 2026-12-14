from math import cos, radians, sin

from entities.yob import Enemy
from graphics.geometry import box_mesh, surface


class Gingerbread(Enemy):
    kind = "gingerbread_henchman"
    hearing, walk, stride = .53, 1.45, .4
    eye_height = .75
    cone_limit = cos(radians(50))
    reaction = .55
    task_buffer = 1.35
    sound = "gingerbread_taps"

    def sight_range(self, flashlight_on, crouched):
        if flashlight_on:
            return 10.5
        return 3.5 if crouched else 5.5

    def chase_speed(self):
        return 3.35 + .68*sin(13*self.clock + self.route[0][0])

    def build(self):
        dough = surface("Burnt sugar", (.23, .077, .024), .96)
        icing = surface("Icing", (.74, .61, .44), .92)
        red = surface("Cinders", (.5, .01, .01), .5, emission=(.52, .008, .003))
        box_mesh(self.node, "cookie", (0, 0, .42), (.32, .15, .38), dough)
        box_mesh(self.node, "head", (0, 0, .745), (.37, .17, .31), dough)
        for side in (-1, 1):
            box_mesh(self.node, "eye", (.082*side, .09, .76), (.046, .02, .05), red)
            box_mesh(self.node, "leg", (.11*side, 0, .135), (.13, .15, .27), dough)
            box_mesh(self.node, "arm", (.22*side, 0, .47), (.14, .14, .23), dough)
            box_mesh(self.node, "icing", (0, .08, .43+.07*side), (.046, .02, .046), icing)
