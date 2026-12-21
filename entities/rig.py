from math import atan2, cos, degrees, hypot, sin, tau

from graphics.geometry import oval, rod, surface, turn

black = surface("Soot", (0.014, 0.009, 0.012), 0.82)
fur = surface("Old fur", (0.44, 0.29, 0.16), 0.98)
coat = surface("Oxblood", (0.225, 0.008, 0.021), 0.89)
glint = surface("Moon", (0.69, 0.84, 0.93), 0.4, emission=(0.71, 0.84, 0.95))
dough = surface("Scorched ginger", (0.261, 0.082, 0.021), 0.9)
sugar = surface("Glaze", (0.68, 0.51, 0.31), 0.49)
coal = surface("Ember", (0.64, 0.008, 0.004), 0.36, emission=(1.5, 0.007, 0.002))


class Rig:
    def __init__(self, parent, boss):
        self.boss = boss
        self.body = parent.attach_new_node("spine")
        self.head = self.body.attach_new_node("head")
        self.head.set_pos(0, 0.18, 1.68) if boss else self.head.set_pos(0, 0.035, 0.726)
        self.limbs = []
        self.eyes = self.head.attach_new_node("buttons")
        self.hem = self.body.attach_new_node("rags")
        if boss:
            self.yob()
        else:
            self.cookie()
        if not boss:
            # Batch icing without collapsing articulated joints.
            for parent, movable in ((self.head,[self.eyes]),(self.body,[self.head,self.hem,*self.limbs])):
                for part in movable:
                    part.detach_node()
                parent.flatten_strong()
                for part in movable:
                    part.reparent_to(parent)
        for node in (self.eyes, self.hem, *self.limbs):
            # Batch in joint-local space so flattening preserves the animation pivot.
            transform = node.get_transform()
            node.clear_transform()
            node.flatten_strong()
            node.set_transform(transform)

    def joint(self, xyz):
        joint = self.body.attach_new_node("joint")
        joint.set_pos(*xyz)
        self.limbs.append(joint)
        return joint

    def yob(self):
        b, h = self.body, self.head
        turn(
            b,
            (0, 0, 0),
            [
                (0.26, 0),
                (0.26, 0.41),
                (0.71, 0.35),
                (1, 0.28),
                (1.36, 0.385),
                (1.49, 0.29),
                (1.54, 0),
            ],
            coat,
            14,
        ).set_sy(0.76)
        oval(b, (0, 0.04, 1.47), (0.44, 0.34, 0.134), fur, 14)
        oval(h, (0, 0, 0), (0.236, 0.219, 0.218), coat)
        oval(h, (0, 0.135, -0.026), (0.17, 0.118, 0.163), black)
        hat = turn(
            h,
            (0, 0, 0.104),
            [(0, 0), (0, 0.294), (0.037, 0.302), (0.048, 0.17), (0.135, 0.204), (0.14, 0)],
            black,
            14,
        )
        hat.set_r(-9)
        for i in range(19):
            a = i * tau / 19
            rod(
                self.hem,
                (0.353 * cos(a), 0.27 * sin(a), 0.52),
                (0.42 * cos(a), 0.33 * sin(a), 0.09 + 0.141 * abs(sin(i * 19))),
                0.083,
                coat,
                0.014,
            )
        for i in range(5):
            oval(b, (0.032, 0.273 - 0.05 * sin(i * 0.78), 0.68 + i * 0.163), (0.032,) * 3, black)
        for s in (-1, 1):
            oval(h, (s * 0.077, 0.245, 0.009), (0.022, 0.012, 0.013), glint)
            arm = self.joint((s * 0.347, 0.021, 1.362))
            rod(arm, (0, 0, 0), (0.125 * s, 0.117, -0.732), 0.158, coat, 0.109)
            oval(arm, (0.125 * s, 0.12, -0.711), (0.133, 0.142, 0.081), fur)
            for i in range(4):
                rod(
                    arm,
                    (s * (0.066 + 0.04 * i), 0.123, -0.747),
                    (s * (0.042 + 0.038 * i), 0.22, -0.977 + 0.037 * i),
                    0.028,
                    black,
                    0.01,
                )
            leg = self.joint((s * 0.171, 0, 0.51))
            rod(leg, (0, 0, 0), (0, 0, -0.41), 0.109, black)
            oval(leg, (0, 0.079, -0.41), (0.129, 0.222, 0.105), black)

    def cookie(self):
        h, b = self.head, self.body
        oval(b, (0, 0, 0.413), (0.174, 0.088, 0.22), dough, 20)
        jam=surface("candied cherry",(.57,.015,.027),.28)
        mint=surface("peppermint",(.027,.33,.19),.32)
        for side in (-1,1):
            oval(b,(side*.052,.079,.551),(.055,.022,.043),jam,12).set_r(side*19)
            oval(h,(side*.109,.073,-.016),(.027,.008,.017),jam,12)
        oval(b,(0,.101,.551),(.027,.018,.027),sugar,12)
        for i in range(32):
            a=i*tau/32
            oval(h,(.152*cos(a),.052,.139*sin(a)),(.017,.012,.017),sugar,8)
        oval(h, (0, 0, 0), (0.191, 0.089, 0.174), dough, 24)
        for i in range(13):
            a = tau * i / 13
            rod(
                h,
                (0.14 * cos(a), 0, 0.131 * sin(a)),
                (0.203 * cos(a), 0, 0.172 * sin(a)),
                0.041,
                black,
                0.006,
                5,
            )
        for i in range(7):
            x = -0.116 + i * 0.032
            rod(
                h,
                (x, 0.081, -0.049 + 0.019 * (i % 2)),
                (x + 0.032, 0.081, -0.049 + 0.019 * ((i + 1) % 2)),
                0.008,
                sugar,
            )
        for i in range(3):
            oval(b, (0, 0.086, 0.328 + i * 0.077), (0.027, 0.014, 0.027), mint if i%2 else jam)
            oval(b,(-.006,.099,.337+i*.077),(.006,.004,.006),sugar,8)
        for s in (-1, 1):
            oval(h, (s * 0.076, 0.079, 0.034), (0.036, 0.019, 0.038), black)
            oval(self.eyes, (s * 0.076, 0.099, 0.034), (0.012,) * 3, coal)
            for is_arm in (True, False):
                joint = self.joint((s * 0.114, 0, 0.531) if is_arm else (s * 0.084, 0, 0.289))
                end = (s * 0.172, 0, -0.163) if is_arm else (s * 0.041, 0, -0.219)
                rod(joint, (0, 0, 0), end, 0.074, dough, 0.067)
                oval(joint, end, (0.072, 0.071, 0.07), dough, 7)
                rod(joint, tuple(v * 0.61 for v in end), tuple(v * 0.72 for v in end), 0.076, sugar)
        rod(h, (-0.108, 0.064, 0.12), (-0.041, 0.095, 0.005), 0.009, sugar)

    def pose(self, t, phase, player, chase, stun):
        swing = sin(phase)
        self.body.set_z(abs(swing) * (0.044 if self.boss else 0.028))
        self.body.set_r(23 if stun else swing * 3 if self.boss else 7 * sin(t * 21) + 4 * swing)
        for limb, sign in zip(self.limbs, (1, -1, -1, 1)):
            limb.set_p(sign * swing * (21 if self.boss else 41))
        self.hem.set_r(swing * 5)
        p = player.body.get_pos(self.body)
        self.head.set_h(max(-52, min(52, -degrees(atan2(p.x, p.y)))) if chase else 7 * sin(t * 2))
        self.head.set_p(
            degrees(atan2(player.eye - self.head.get_z(), max(0.4, hypot(p.x, p.y))))
            if chase
            else 0
        )
        self.head.set_r(7 * sin(t * 1.7) if self.boss else 12 * sin(t * 13))
