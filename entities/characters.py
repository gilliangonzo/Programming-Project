"""Each subclass supplies its appearance and changes one gameplay rule."""

from math import cos, sin, tau
from pathlib import Path

from panda3d.core import Filename, NodePath

from graphics.geometry import smooth_oval as oval, rod, surface

INK = surface("espresso", (.012, .007, .009), .27)
WHITE = surface("porcelain", (.94, .92, .87), .24)
GLINT = surface("catchlight", (1, 1, 1), .1, emission=(.7, .7, .7))
WIRE = surface("tortoiseshell", (.043, .017, .009), .28, metallic=.42)
SIDES = (-1, 1)


class PlayableCharacter:
    """Shared defaults let a subclass specify only the traits it changes."""

    name, role, tagline = "Guest", "Visitor", "Standard equipment"
    skin_color = (.72, .39, .235)
    hair_color = (.05, .023, .013)
    primary_color = (.052, .074, .109)
    secondary_color = (.03, .042, .061)
    accent_color = (.94, .57, .18)
    glasses_style = "none"
    sprint_multiplier = stamina_regen_multiplier = noise_multiplier = 1.0
    flashlight_drain_multiplier = crouch_multiplier = 1.0
    task_tolerance_bonus = 0
    carry_speed_penalty = .12
    bonus_ornaments = bonus_wire_kits = 0
    vault_duration = .42
    ratings = (.6, .6, .6)

    def __init__(self):
        self.glb_path = Path(__file__).resolve().parents[1] / "assets/models/chars" / (self.name.lower() + ".glb")
        self.skin = surface("complexion", self.skin_color, .72)
        self.hair = surface("hair", self.hair_color, .74)
        self.fabric = surface("jacket", self.primary_color, .88)
        self.trim = surface("trim", self.secondary_color, .86)
        self.accent = surface("accent", self.accent_color, .63)

    def apply_to_player(self, player):
        """Recompute from class defaults so retries never stack bonuses."""
        player.character = self
        player.SPRINT_SPEED = type(player).SPRINT_SPEED * self.sprint_multiplier
        player.CROUCH_SPEED = type(player).CROUCH_SPEED * self.crouch_multiplier
        player.hand.tint(self)

    def modify_flashlight_drain(self, rate):
        return rate

    def modify_task_tolerance(self, window):
        return window

    def modify_noise_radius(self, radius):
        return radius

    def modify_throw_speed(self, speed):
        return speed

    def modify_carry_penalty(self, penalty):
        return penalty

    def get_summary_lines(self):
        """Return the labels shared by the selection card and loadout."""
        bonus = "Standard kit"
        if self.bonus_ornaments:
            bonus = f"+{self.bonus_ornaments} ornaments"
        if self.bonus_wire_kits:
            bonus = f"+{self.bonus_wire_kits} wire kit"
        return self.name, self.role, self.tagline, bonus

    def load_or_build_model(self, loader):
        """Center a drop-in Blender model or the procedural one at boot level."""
        if self.glb_path.is_file():
            model = loader.loadModel(Filename.from_os_specific(str(self.glb_path)))
        else:
            model = self.build_procedural_model()
        low, high = model.get_tight_bounds()
        scale = 1.55 / (high.z - low.z)
        root = NodePath(self.name)
        model.reparent_to(root)
        model.set_scale(model.get_scale() * scale)
        center = (low + high) * .5
        center.z = low.z
        model.set_pos((model.get_pos() - center) * scale)
        return root

    def build_procedural_model(self):
        """Keep moving parts on separate pivots and batch the fixed details."""
        model = NodePath("doll")
        body = model.attach_new_node("body")
        oval(body, (0, 0, .58), (.31, .252, .386), self.fabric, 24)
        oval(body, (0, .08, .845), (.339, .27, .145), self.fabric, 20)
        self.build_zipper(body)
        for side in SIDES:
            arm = model.attach_new_node(f"arm{side}")
            arm.set_pos(side * .31, 0, .745)
            arm.set_r(-side * 14)
            oval(arm, (0, 0, -.125), (.105, .11, .208), self.fabric, 16)
            oval(arm, (0, 0, -.27), (.101, .105, .055), self.trim)
            oval(arm, (0, -.013, -.335), (.089, .093, .09), self.skin)
            foot = model.attach_new_node(f"foot{side}")
            foot.set_pos(side * .146, 0, .27)
            oval(foot, (0, 0, -.064), (.111, .114, .162), self.trim)
            oval(foot, (0, -.044, -.171), (.14, .176, .098), INK, 16)
            oval(foot, (0, -.046, -.208), (.141, .174, .059), self.accent, 16)
            rod(body, (side * .09, -.203, .829), (side * .105, -.25, .649), .011, self.accent)
        head = model.attach_new_node("head")
        head.set_z(1.153)
        self.build_head_shape(head)
        eyes = head.attach_new_node("eyes")
        eyes.set_z(-.014)
        lids = head.attach_new_node("eyelids")
        for side in SIDES:
            oval(lids, (side*.158, -.348, 0), (.12, .072, .136), self.skin, 20)
            oval(lids, (side*.158, -.415, -.004), (.092, .009, .008), INK, 16)
            oval(head, (.39 * side, 0, -.048), (.074, .079, .101), self.skin, 16)
            x = side * .158
            oval(eyes, (x, -.315, 0), (.117, .072, .134), WHITE, 20)
            oval(eyes, (x * .89, -.377, 0), (.065, .031, .087), INK, 20)
            oval(eyes, (x * .89 - .019, -.407, .036), (.021, .01, .024), GLINT)
        lids.set_z(-.014)
        lids.hide()
        oval(head, (0, -.345, -.099), (.043, .047, .033), self.skin)
        oval(head, (0, -.324, -.17), (.048, .015, .019), INK)
        self.build_glasses(head)
        self.build_hair(head.attach_new_node("hair"))
        self.build_accessories(head, body)
        for part in [body, eyes, head.find("hair"), head.find("glasses-*")]:
            if not part.is_empty():
                part.flatten_strong()
        return model

    def build_zipper(self, body):
        """Follow the rounded front of the coat."""
        points = [(0, -.255, .51), (0, -.257, .61), (0, -.242, .71), (0, -.211, .805)]
        for a, b in zip(points, points[1:]):
            rod(body, a, b, .008, self.trim)

    def build_head_shape(self, head):
        """The default face has full rounded cheeks."""
        oval(head, (0, 0, 0), (.423, .361, .368), self.skin, 32)

    def build_glasses(self, head):
        """Open wire frames leave the pupils unobstructed."""
        if self.glasses_style == "none":
            return
        frame = head.attach_new_node("glasses-" + self.glasses_style)
        for side in SIDES:
            if self.glasses_style == "round":
                points = [(.149*cos(i*tau/28), .149*sin(i*tau/28)) for i in range(28)]
            else:
                points = [(-.149, -.122), (.149, -.122), (.149, .122), (-.149, .122)]
            loop = [(side * .163 + x, -.424, z - .014) for x, z in points]
            for a, b in zip(loop, loop[1:] + loop[:1]):
                rod(frame, a, b, .009, WIRE)
            rod(frame, (side*.312, -.424, -.014), (side*.423, .005, .01), .009, WIRE)
        rod(frame, (-.025, -.424, .016), (.025, -.424, .016), .013, WIRE)

    def build_hair(self, head):
        """Add the back and side hair shared by the longer cuts."""
        oval(head, (0, .11, .124), (.445, .354, .324), self.hair, 24)
        for side in SIDES:
            oval(head, (side*.374, -.017, .148), (.089, .22, .189), self.hair, 16)

    def build_accessories(self, head, body):
        """Optional hook for extra clothing or equipment."""


class Paul(PlayableCharacter):
    """Scout with round spectacles and a wavy mod cut."""
    name, role = "Paul", "Scout"
    tagline = "8% faster sprint  /  20% less light drain"
    glasses_style = "round"
    hair_color = (.025, .012, .009)
    sprint_multiplier = 1.08
    flashlight_drain_multiplier = .8
    ratings = (1, .6, .75)

    def modify_flashlight_drain(self, rate):
        return rate * self.flashlight_drain_multiplier

    def build_hair(self, head):
        super().build_hair(head)
        for i in range(16):
            a = i*tau/16
            oval(head, (.363*cos(a), .294*sin(a), .202 - .062*sin(a) + .024*cos(5*a)),
                 (.123, .124, .144), self.hair, 16)
        for i in range(-2, 3):
            oval(head, (.135*i, -.227, .297 - .017*i*i), (.158, .151, .132), self.hair, 16)


class Seth(PlayableCharacter):
    """Mechanic with symmetrical curtain bangs."""
    name, role = "Seth", "Mechanic"
    tagline = "20% wider oven and splice windows"
    glasses_style = "round"
    primary_color = (.61, .245, .014)
    hair_color = (.095, .038, .017)
    skin_color = (.78, .452, .279)
    bonus_wire_kits = 1
    task_tolerance_bonus = .2
    ratings = (.6, .6, 1)

    def modify_task_tolerance(self, window):
        return window * (1 + self.task_tolerance_bonus)

    def build_hair(self, head):
        super().build_hair(head)
        for side in SIDES:
            for i in range(3):
                lock = oval(head, (side*(.2+.059*i), -.215+.042*i, .294-.052*i),
                            (.244, .146, .106), self.hair, 20)
                lock.set_r(side*(29 + i*11))


class Sebastian(PlayableCharacter):
    """Sneaker with close cropped sides and a compact curly crown."""
    name, role = "Sebastian", "Sneaker"
    tagline = "25% quieter steps and slides  /  10% faster crouch"
    primary_color = (.008, .14, .104)
    skin_color = (.43, .185, .088)
    hair_color = (.018, .009, .008)
    accent_color = (.73, .139, .052)
    noise_multiplier = .75
    crouch_multiplier = 1.1
    ratings = (.74, 1, .6)

    def modify_noise_radius(self, radius):
        return radius * self.noise_multiplier

    def build_hair(self, head):
        oval(head, (0, .049, .172), (.414, .343, .254), self.hair, 24)
        for i in range(-4, 5):
            for j in range(-3, 4):
                d = (i/4.4)**2 + (j/3.6)**2
                if d <= 1:
                    oval(head, (.085*i, .084*j, .399 - .085*d + .011*sin(8*i+j)),
                         (.084, .082, .081), self.hair, 12)

    def build_accessories(self, head, body):
        for z in (.783, .849):
            oval(body, (0, 0, z), (.352, .314, .073), self.accent, 24)
        oval(body, (.17, -.251, .681), (.081, .054, .175), self.accent).set_r(-13)


class Nick(PlayableCharacter):
    """Distractor with a narrower jaw, raised brows and windblown hair."""
    name, role = "Nick", "Distractor"
    tagline = "25% faster throws  /  quicker vaults"
    primary_color = (.009, .079, .6)
    hair_color = (.94, .58, .109)
    skin_color = (.95, .659, .457)
    bonus_ornaments = 2
    vault_duration = .34
    ratings = (.8, .6, .86)

    def build_zipper(self, body):
        rod(body, (0, -.268, .403), (0, -.268, .783), .008, self.trim)

    def modify_throw_speed(self, speed):
        return speed * 1.25

    def build_head_shape(self, head):
        oval(head, (0, 0, .044), (.397, .36, .332), self.skin, 28)
        oval(head, (0, -.037, -.093), (.322, .307, .278), self.skin, 24)
        for side in SIDES:
            oval(head, (side*.16, -.311, .135), (.135, .044, .053), self.skin).set_r(-side*13)
            oval(head, (side*.16, -.365, .139), (.101, .021, .021), self.hair).set_r(-side*13)

    def build_hair(self, head):
        super().build_hair(head)
        for i in range(-4, 5):
            tuft = oval(head, (.082*i, -.197+.05*cos(i*4), .355-.006*i*i),
                        (.092, .138, .185), self.hair, 16)
            tuft.set_hpr(0, 18*sin(i*2), 47*sin(i*4+1))

    def build_accessories(self, head, body):
        for i in range(3):
            oval(body, (0, 0, .408+.141*i), (.329, .271, .114), self.fabric, 20)


class Dennis(PlayableCharacter):
    """Hauler with a chestnut fringe and a compact pack."""
    name, role = "Dennis", "Hauler"
    tagline = "18% faster recovery  /  only 5% gift slowdown"
    primary_color = (.212, .009, .028)
    hair_color = (.241, .084, .03)
    skin_color = (.69, .347, .184)
    glasses_style = "rectangle"
    stamina_regen_multiplier = 1.18
    carry_speed_penalty = .05
    ratings = (.76, .6, .9)

    def build_zipper(self, body):
        """The pullover has no front opening."""

    def modify_carry_penalty(self, penalty):
        return min(penalty, self.carry_speed_penalty)

    def build_hair(self, head):
        super().build_hair(head)
        for i in range(-3, 4):
            lock = oval(head, (.1*i, -.244, .319-.009*i*i+.031*sin(i*4)),
                        (.088, .154, .211), self.hair, 16)
            lock.set_r(39 + 23*cos(5*i))

    def build_accessories(self, head, body):
        oval(body, (0, .257, .59), (.279, .144, .275), self.trim, 16)
        oval(body, (0, .365, .538), (.202, .075, .143), self.fabric)
        for side in SIDES:
            oval(body, (side*.233, -.137, .648), (.043, .066, .202), self.trim)


CHARACTER_CLASSES = [Paul, Seth, Sebastian, Nick, Dennis]


def create_character(name: str) -> PlayableCharacter:
    """Return a fresh character, defaulting to Paul for old save files."""
    return next((cls for cls in CHARACTER_CLASSES if cls.name == name), Paul)()
