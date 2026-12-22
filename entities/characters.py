"""Playable character meshes, passive traits and active class abilities."""

from itertools import pairwise
from math import cos, exp, pi, sin, tau
from pathlib import Path

from panda3d.core import (
    BitMask32,
    Filename,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexArrayFormat,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    InternalName,
    NodePath,
    TransparencyAttrib,
    Vec3,
)

from graphics.atmosphere import contact_shadow
from systems.navigation import clear_view
from graphics.geometry import smooth_oval as oval
from graphics.geometry import surface

INK = surface("espresso", (.012, .007, .009), .27)
WHITE = surface("porcelain", (.34, .318, .29), .24)
GLINT = surface("catchlight", (1, 1, 1), .1, emission=(.7, .7, .7))
WIRE = surface("tortoiseshell", (.043, .017, .009), .28, metallic=.42)
SIDES = (-1, 1)
vertex_format = GeomVertexFormat(GeomVertexFormat.get_v3n3c4t2())
tangents = GeomVertexArrayFormat()
tangents.add_column(InternalName.get_tangent(), 4, Geom.NT_float32, Geom.C_vector)
vertex_format.add_array(tangents)
SHELL_FORMAT = GeomVertexFormat.register_format(vertex_format)


def _smooth_mesh(parent, name, positions, faces, mat, colors=None):
    """Average area-weighted face normals across the shared shell vertices."""
    normals = [Vec3() for _ in positions]
    data = GeomVertexData(name, SHELL_FORMAT, Geom.UH_static)
    triangles = GeomTriangles(Geom.UH_static)
    for a, b, c in faces:
        normal = (positions[b] - positions[a]).cross(positions[c] - positions[a])
        for i in (a, b, c):
            normals[i] += normal
        triangles.add_vertices(a, b, c)
    vertex, normal, color, uv, tangent = (
        GeomVertexWriter(data, column) for column in ("vertex", "normal", "color", "texcoord", "tangent")
    )
    for i, (point, direction) in enumerate(zip(positions, normals)):
        vertex.add_data3(point)
        direction.normalize()
        normal.add_data3(direction)
        basis = Vec3(1, 0, 0) if abs(direction.z) > .9 else Vec3(0, 0, 1)
        tangent.add_data4(*basis.cross(direction).normalized(), 1)
        color.add_data4(*(colors[i] if colors is not None else (1, 1, 1, 1)))
        uv.add_data2(0, 0)
    geom = Geom(data)
    geom.add_primitive(triangles)
    node = GeomNode(name)
    node.add_geom(geom)
    path = parent.attach_new_node(node)
    path.set_material(mat[0])
    return path


def _strip(faces, a, b, segments):
    for i in range(segments):
        j = (i + 1) % segments
        faces.extend(((a + i, a + j, b + i), (a + j, b + j, b + i)))


def _build_lofted_mesh(parent, name, profile, mat, segments=24, *, shade=None, shape=None):
    """Loft elliptical rings from bottom to top with single-vertex poles."""
    points, faces, colors = [Vec3(profile[0][3], profile[0][4], profile[0][0])], [], []
    if shade:
        colors.append(shade(0, 0))
    for ring, (z, rx, ry, x, y) in enumerate(profile[1:-1], 1):
        start = len(points)
        for i in range(segments):
            angle = i * tau / segments
            point = Vec3(x + rx * cos(angle), y + ry * sin(angle), z)
            points.append(shape(point, angle) if shape else point)
            if shade:
                colors.append(shade(ring, angle))
        if ring == 1:
            faces.extend((0, start + (i + 1) % segments, start + i) for i in range(segments))
        else:
            _strip(faces, start - segments, start, segments)
    z, _, _, x, y = profile[-1]
    top = len(points)
    points.append(Vec3(x, y, z))
    if shade:
        colors.append(shade(len(profile) - 1, 0))
    faces.extend((start + i, start + (i + 1) % segments, top) for i in range(segments))
    return _smooth_mesh(parent, name, points, faces, mat, colors if shade else None)


def _build_swept_tube(parent, name, path, radius, mat, *, closed=False):
    """Sweep one circular wire along a planar curve or an eyeglass temple."""
    path = [Vec3(*p) for p in path]
    points, faces = [], []
    sides = 8
    reference = Vec3(0, 1, 0)
    if (closed and all(p.z == path[0].z for p in path)) or (
            not closed and abs(path[-1].y - path[0].y) > abs(path[-1].z - path[0].z)):
        reference = Vec3(0, 0, 1)
    for i, point in enumerate(path):
        a = path[i - 1] if closed or i > 0 else point
        b = path[(i + 1) % len(path)] if closed or i < len(path) - 1 else point
        tangent = (b - a).normalized()
        axis = tangent.cross(reference)
        axis.normalize()
        cross = tangent.cross(axis)
        for j in range(sides):
            angle = j * tau / sides
            points.append(point + (axis * cos(angle) + cross * sin(angle)) * radius)
        if i:
            _strip(faces, (i - 1) * sides, i * sides, sides)
    if closed:
        _strip(faces, (len(path) - 1) * sides, 0, sides)
    else:
        for i in range(1, sides - 1):
            faces.extend(((0, i + 1, i), (len(points) - sides, len(points) - sides + i,
                                           len(points) - sides + i + 1)))
    return _smooth_mesh(parent, name, points, faces, mat)


def _build_sculpted_hair_shell(parent, profile, head_profile, mat):
    """One crown-to-hairline surface, curled inward under its scalloped edge."""
    taper, height, wave, sweep, split, curls, fringe = profile
    points, faces, colors = [], [], []
    segments, rings = 48, 14
    for j in range(rings):
        t = (j + 1) / rings
        for i in range(segments):
            a = i * tau / segments
            front = max(0, -sin(a))
            part = exp(-((cos(a) / .14) ** 2)) * front**6
            edge = 1.99 - taper - fringe * front**3 - split * part
            edge += wave * sin(7 * a + .8) * (.32 + .68 * front)
            edge -= sweep * cos(a) * front**2
            angle = t * max(.62, edge)
            az = a + sweep * (1 - t) * sin(a)
            groove = wave * .050 * sin(10 * az + 5 * t) * sin(pi * t ** .74)
            texture = curls * .020 * sin(21 * az + 16 * t) * sin(17 * t - 8 * az)
            inset = .030 * max(0, (t - .91) / .09) ** 2
            r = sin(angle)
            x = (.453 + groove + texture - inset) * r * cos(az)
            y = (.386 + groove + texture - inset) * r * sin(az) + .012
            z = .009 + (.380 + height + texture - inset) * cos(angle)
            z -= split * .034 * part * sin(pi * t)
            # Tuck the final rows into the scalp, even on the high sections of the fringe.
            blend = max(0, (t - .76) / .24) ** 1.6
            if blend:
                z = min(z, head_profile[-1][0] - .024 * blend)
                for low, high in pairwise(head_profile):
                    if low[0] <= z <= high[0]:
                        alpha = (z - low[0]) / (high[0] - low[0])
                        rx, ry, cx, cy = (a0 + (b0 - a0) * alpha
                                          for a0, b0 in zip(low[1:], high[1:]))
                        target_x = cx + (rx - .013) * cos(az)
                        target_y = cy + (ry - .013) * sin(az)
                        x += (target_x - x) * blend
                        y += (target_y - y) * blend
                        break
            points.append(Vec3(x, y, z))
            value = .97 - .36 * t**3 + .055 * sin(10 * az + 5 * t) * sin(pi * t)
            colors.append((value, value, value, 1))
        if j:
            _strip(faces, j * segments, (j - 1) * segments, segments)
    points.append(Vec3(0, .012, .389 + height))
    colors.append((.99, .99, .99, 1))
    faces.extend((i, (i + 1) % segments, len(points) - 1) for i in range(segments))
    return _smooth_mesh(parent, "sculpted-hair-shell", points, faces, mat, colors)


class PlayableCharacter:
    """Shared defaults let a subclass specify only the traits it changes."""

    name, role, tagline = "Guest", "Visitor", "Standard equipment"
    skin_color = (.72, .39, .235)
    hair_color = (.05, .023, .013)
    primary_color = (.052, .074, .109)
    secondary_color = (.03, .042, .061)
    accent_color = (.94, .57, .18)
    glasses_style = "none"
    hair_profile = (0, .045, .12, 0, 0, 0, .93)
    jaw_width = 1.0
    head_profile = (
        (-.348, 0, 0, 0, -.037), (-.332, .103, .118, 0, -.046),
        (-.289, .213, .202, 0, -.039), (-.223, .317, .269, 0, -.027),
        (-.142, .379, .316, 0, -.008), (-.049, .415, .352, 0, 0),
        (.059, .421, .354, 0, 0), (.153, .393, .326, 0, .008),
        (.227, .340, .281, 0, .014), (.295, .255, .214, 0, .016),
        (.344, .156, .140, 0, .018), (.373, 0, 0, 0, .02),
    )
    sprint_multiplier = stamina_regen_multiplier = noise_multiplier = 1.0
    flashlight_drain_multiplier = crouch_multiplier = 1.0
    task_tolerance_bonus = 0
    carry_speed_penalty = .12
    bonus_ornaments = bonus_wire_kits = 0
    vault_duration = .42
    ratings = (.6, .6, .6)


    ability_name = "NONE"
    ability_cooldown = 1
    ability_short_desc = ""
    poster_caption = ""
    death_quips = ("Santa called.", "A cookie called.")

    def activate_ability(self, player, game_world) -> tuple[bool, str]:
        return False, "UNAVAILABLE"

    def get_incident_report(self, killer_name):
        return self.death_quips[1 if "gingerbread" in killer_name.lower() else 0]

    def __init__(self):
        self.glb_path = Path(__file__).resolve().parents[1] / "assets/models/chars" / (self.name.lower() + ".glb")
        self.face_rings = tuple(
            (z, rx * (1 + (self.jaw_width - 1) * exp(-((z + .225) / .13)**2)), ry, x, y)
            for z, rx, ry, x, y in self.head_profile
        )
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
        scale = 1.72 / (high.z - low.z)
        root = NodePath(self.name)
        model.reparent_to(root)
        model.set_scale(model.get_scale() * scale)
        center = (low + high) * .5
        center.z = low.z
        model.set_pos((model.get_pos() - center) * scale)
        contact_shadow(root, .48, .36)
        return root

    def build_procedural_model(self):
        """Keep moving parts on separate pivots and batch the fixed details."""
        model = NodePath("doll")
        body = model.attach_new_node("body")
        body.set_scale(.615,.62,.92)
        body.set_pos(0,0,.512)
        body.set_p(4)
        def fabric_shade(ring, angle):
            shade = .92 + .08 * cos(angle + 1.4) - (.32 if ring < 4 or ring > 9 else .06)
            return shade, shade, shade, 1

        _build_lofted_mesh(body, "coat-shell", (
            (.215, 0, 0, 0, .015), (.237, .171, .136, 0, .015),
            (.277, .253, .187, 0, .02), (.351, .289, .216, 0, .018),
            (.455, .302, .234, 0, .019), (.58, .316, .247, 0, .022),
            (.70, .337, .247, 0, .029), (.796, .345, .226, 0, .042),
            (.863, .313, .197, 0, .043), (.917, .242, .162, 0, .039),
            (.953, .159, .127, 0, .032), (.997, .116, .097, 0, .023),
            (1.049, .108, .08, 0, .022), (1.063, 0, 0, 0, .022),
        ), self.fabric, shade=fabric_shade)
        self.build_zipper(body)
        # Contrast piping follows the shoulder and waist of the parka.
        for z,w,d,y in ((.306,.277,.205,.019),(.836,.333,.214,.042)):
            _build_swept_tube(body,"bound seam",[
                (w*cos(i*tau/32),y+d*sin(i*tau/32),z) for i in range(32)
            ],.009,self.accent,closed=True)
        for side in SIDES:
            _build_swept_tube(body,"raglan seam",[
                (.13*side,-.143,.922),(.20*side,-.139,.835),
                (.264*side,-.114,.736),(.305*side,-.064,.652)
            ],.012,self.trim)
        oval(body,(-.144,-.201,.685),(.059,.014,.061),self.trim,16)
        for i in range(3):
            a=i*pi/3
            _build_swept_tube(body,"snow badge",[
                (-.144+s*.044*cos(a),-.217,.685+s*.044*sin(a)) for s in SIDES
            ],.006,self.accent)
        # Raised collar, turned cuffs and pocket welts keep seams visible in silhouette.
        _build_lofted_mesh(body, "storm collar", (
            (.88,0,0,0,0),(.90,.267,.20,0,.024),(.966,.219,.176,0,.018),
            (1.012,.201,.168,0,.021),(1.019,.147,.128,0,.021),
            (.93,.132,.11,0,.023),(.92,0,0,0,0)), self.trim)
        if self.name == "Nick":
            for z,w,d in ((.36,.29,.22),(.49,.31,.24),(.62,.326,.25),(.75,.345,.24)):
                _build_swept_tube(body, "quilt seam", [
                    (w*cos(i*tau/32),.025+d*sin(i*tau/32),z) for i in range(32)
                ], .008, self.trim, closed=True)
        for side in SIDES:
            _build_swept_tube(body, "welt", [
                (side*.132,-.194,.397),(side*.178,-.179,.478),(side*.231,-.15,.556)
            ], .018, self.trim)
            if self.name == "Seth":
                _build_swept_tube(body, "drawstring", [
                    (side*.104,-.162,.93),(side*.097,-.21,.78),(side*.115,-.223,.657)
                ],.009, INK)
        for side in SIDES:
            arm = model.attach_new_node(f"arm{side}")
            arm.set_pos(side * .196, -.032, 1.235)
            arm.set_scale(.63,.68,1.57)
            arm.set_r(-side * 4)
            _build_lofted_mesh(arm, "sleeve-shell", (
                (-.308, 0, 0, 0, -.02), (-.295, .064, .074, 0, -.016),
                (-.262, .087, .091, 0, -.009), (-.171, .099, .106, 0, .016),
                (-.084, .106, .108, 0, .017), (.009, .113, .112, 0, .012),
                (.073, .089, .094, -side * .013, .011), (.104, 0, 0, -side * .027, .007),
            ), self.fabric, 16, shade=lambda i, a: (.51,.47,.42,1) if i in (1,3) else (.86,.86,.84,1))
            _build_lofted_mesh(arm, "cuff", (
                (-.302,0,0,0,0),(-.3,.081,.086,0,-.014),
                (-.267,.092,.099,0,-.012),(-.263,0,0,0,0)), self.trim,16)
            oval(arm, (0, -.029, -.326), (.07, .077, .054), self.trim, 16)
            oval(arm, (-side*.051, -.085, -.321), (.037, .044, .029), self.trim, 12)
            foot = model.attach_new_node(f"foot{side}")
            foot.set_pos(side * .097, .012, .79)
            foot.set_scale(.68,.79,1)
            _build_lofted_mesh(foot, "leg-shell", (
                (-.702, 0, 0, 0, -.014), (-.645, .075, .073, 0, -.012),
                (-.466, .091, .103, 0, .01), (-.316, .102, .108, 0, .017),
                (-.133, .11, .109, 0, .004), (.01, .086, .082, 0, 0),
                (.087, 0, 0, 0, 0),
            ), self.trim, 16, shade=lambda i, a: (.43,.39,.34,1) if i < 3 else (.84,.83,.81,1))
            boot = _build_lofted_mesh(foot, "boot-shell", (
                (-.283, 0, 0, 0, -.04), (-.279, .098, .133, 0, -.052),
                (-.26, .133, .165, 0, -.052), (-.227, .14, .167, 0, -.053),
                (-.195, .125, .141, 0, -.043), (-.162, .104, .103, 0, -.015),
                (-.131, .082, .078, 0, -.003), (-.106, 0, 0, 0, 0),
            ), self.trim, 20, shade=lambda ring, _: (
                (.51, .51, .54, 1) if ring < 4 else (.96, .96, 1, 1)
            ))
            boot.set_z(-.505)
            oval(foot,(0,-.057,-.776),(.137,.17,.019),INK,16)
            for j in range(3):
                z=-.715+.025*j
                _build_swept_tube(foot,"boot lace",[
                    (-.071,-.176+.02*j,z),(0,-.213+.024*j,z+.006),
                    (.071,-.176+.02*j,z)
                ],.008,self.accent)
        head = model.attach_new_node("head")
        head.set_pos(0, -.081, 1.56)
        head.set_scale(.263,.33,.395)
        head.set_p(-4)
        self.build_head_shape(head)
        eyes = head.attach_new_node("eyes")
        eyes.set_z(-.014)
        lids = head.attach_new_node("eyelids")
        shadow = surface("orbital shadow", tuple(c*.39 for c in self.skin_color), .89)
        for side in SIDES:
            x = side * .146
            oval(head, (.39 * side, 0, -.048), (.051, .063, .093), self.skin, 16)
            oval(head, (x,-.327,-.017), (.111,.029,.059), shadow, 20)
            oval(head, (x,-.337,.041), (.115,.034,.023), self.hair, 20).set_r(-side*9)
            oval(eyes, (x,-.352,0), (.075,.019,.026), WHITE, 20)
            oval(eyes, (x,-.37,0), (.031,.011,.027), self.hair, 16)
            oval(eyes, (x,-.378,0), (.017,.007,.021), INK, 16)
            oval(head,(side*.389,-.037,-.052),(.032,.039,.060),shadow,12)
            oval(eyes, (x-.009,-.381,.009), (.006,.004,.005), GLINT)
            oval(lids, (x,-.365,0), (.083,.019,.032), self.skin, 16)
            oval(lids, (x,-.384,-.004), (.071,.005,.004), INK)
        lids.set_z(-.014)
        lids.hide()
        _build_lofted_mesh(head, "nose bridge", (
            (-.146,0,0,0,-.35),(-.121,.052,.042,0,-.363),
            (-.098,.046,.061,0,-.375),(.012,.032,.042,0,-.35),
            (.089,0,0,0,-.32)), self.skin, 16)
        oval(head, (0, -.312, -.18), (.094, .018, .008), INK)
        self.build_glasses(head)
        self.build_hair(head.attach_new_node("hair"))
        self.build_accessories(head, body)
        for part in [eyes, lids]:
            if not part.is_empty():
                part.flatten_strong()
        return model

    def build_zipper(self, body):
        """Follow the rounded front of the coat."""
        points = [(0, -.211, .46), (0, -.228, .58), (0, -.22, .7),
                  (0, -.187, .797), (0, -.153, .863), (0, -.128, .917)]
        _build_swept_tube(body, "zipper", points, .008, self.trim)

    def build_head_shape(self, head):
        """The default face has full rounded cheeks."""
        _build_lofted_mesh(head, "face-shell", self.face_rings, self.skin, 36)

    def build_glasses(self, head):
        """Open wire frames leave the pupils unobstructed."""
        if self.glasses_style == "none":
            return
        frame = head.attach_new_node("glasses-" + self.glasses_style)
        frame.set_scale(.91,.921,.76)
        glass = surface("smoked lenses", (.66, .70, .75), .28)
        glass[0].set_base_color((.66, .70, .75, .10))
        for side in SIDES:
            if self.glasses_style == "round":
                points = [(.147 * cos(i * tau / 32), .147 * sin(i * tau / 32)) for i in range(32)]
            else:
                points = []
                for cx, cz, start in ((.126, .108, 0), (-.126, .108, pi / 2),
                                       (-.126, -.108, pi), (.126, -.108, 3 * pi / 2)):
                    for i in range(5):
                        a = start + i * pi / 8
                        points.append((cx + .018 * cos(a), cz + .018 * sin(a)))
            loop = [(side * .162 + x, -.444 + .034 * (side * .162 + x)**2, z - .014)
                    for x, z in points]
            _build_swept_tube(frame, "rim", loop, .006, WIRE, closed=True)
            _build_swept_tube(frame, "temple", [(side*.306, -.436, .009),
                (side*.364, -.365, .012), (side*.399, -.18, .011),
                (side*.424, -.045, -.008), (side*.423, .025, -.033)], .009, WIRE)
            lens_points = [Vec3(side * .162, -.446, -.014), *(Vec3(*p) for p in loop)]
            lens = _smooth_mesh(frame, "smoked-lens", lens_points,
                                [(0, i + 1, (i + 1) % len(loop) + 1) for i in range(len(loop))], glass)
            lens.set_transparency(TransparencyAttrib.M_alpha)
            lens.set_depth_write(False)
            lens.hide(BitMask32.bit(2))
        _build_swept_tube(frame, "bridge", [(-.025, -.444, .009), (0, -.458, .024),
                                          (.025, -.444, .009)], .011, WIRE)

    def build_hair(self, head):
        _build_sculpted_hair_shell(head, self.hair_profile, self.face_rings, self.hair)

    def build_accessories(self, head, body):
        """Optional hook for extra clothing or equipment."""


# Written by Paul.
class Paul(PlayableCharacter):
    """Scout with round spectacles and a wavy mod cut."""
    name, role = "Paul", "Scout"
    tagline = "8% faster sprint  /  20% less light drain"
    glasses_style = "round"
    jaw_width = .96
    hair_profile = (0, .057, .20, .08, 0, .35, .91)
    hair_color = (.025, .012, .009)
    sprint_multiplier = 1.08
    flashlight_drain_multiplier = .8
    ratings = (1, .6, .75)


    ability_name = "FLASH BURST"
    ability_cooldown = 28
    ability_short_desc = "Blind facing enemies for 2.2s. Costs 12% charge."
    poster_caption = "CHECK YOUR BATTERY, BRO."
    death_quips = ("Paul flashed Santa. The batteries filed for leave.", "Paul checked the battery. The cookie checked Paul.")

    def activate_ability(self, player, game_world) -> tuple[bool, str]:
        if player.charge < .12:
            return False, "NO BATTERY"
        player.charge -= .12
        if not player.flashlight_on:
            game_world.toggle_flashlight()
        player.flash = .3
        floor = game_world.floor
        origin = player.view.get_pos(floor.root)
        forward = player.view.get_quat(floor.root).get_forward()
        for enemy in game_world.round.active:
            eyes = enemy.node.get_pos() + Vec3(0, 0, enemy.eye_height)
            ray = eyes - origin
            toward = Vec3(-ray.x, -ray.y, 0).normalized()
            facing = enemy.node.get_quat().get_forward().dot(toward)
            if (ray.length() <= 10 and forward.dot(ray.normalized()) > .87
                    and facing > .25 and clear_view(floor.collision.bounds, origin, eyes)):
                enemy.stun = max(enemy.stun, 2.2)
        game_world.round.audio.play("sabotage_zap", volume=.5)
        return True, "FLASH BURST!"

    def modify_flashlight_drain(self, rate):
        return rate * self.flashlight_drain_multiplier


# Written by Seth.
class Seth(PlayableCharacter):
    """Mechanic with symmetrical curtain bangs."""
    name, role = "Seth", "Mechanic"
    tagline = "20% wider oven and winch windows"
    glasses_style = "round"
    primary_color = (.145, .115, .049)
    jaw_width = 1.06
    hair_profile = (-.02, .034, .055, 0, .55, 0, .84)
    hair_color = (.095, .038, .017)
    skin_color = (.78, .452, .279)
    bonus_wire_kits = 1
    task_tolerance_bonus = .2
    ratings = (.6, .6, 1)


    ability_name = "OVERCLOCK"
    ability_cooldown = 30
    ability_short_desc = "Complete one segment or rig a wire ahead."
    poster_caption = "LAST SEEN DEBATING THE OVEN."
    death_quips = ("Seth asked Santa for the maintenance log.", "Seth voided the warranty on a gingerbread man.")

    def activate_ability(self, player, game_world) -> tuple[bool, str]:
        run = game_world.round
        if run.tasks.overclock(player):
            game_world.task_keys.clear()
            return True, "SEGMENT LOCKED"
        if run.sabotage.quick_wire(player):
            return True, "SNARE ARMED"
        return False, "NEED A STATION OR WIRE SPACE"

    def modify_task_tolerance(self, window):
        return window * (1 + self.task_tolerance_bonus)


# Written by Sebastian.
class Sebastian(PlayableCharacter):
    """Sneaker with close cropped sides and a compact curly crown."""
    name, role = "Sebastian", "Sneaker"
    tagline = "25% quieter steps and slides  /  10% faster crouch"
    primary_color = (.016, .083, .077)
    skin_color = (.63, .34, .185)
    jaw_width = 1.02
    hair_profile = (.48, .109, .074, 0, 0, 1.0, .49)
    hair_color = (.018, .009, .008)
    accent_color = (.73, .139, .052)
    noise_multiplier = .75
    crouch_multiplier = 1.1
    ratings = (.74, 1, .6)


    ability_name = "GHOST STEP"
    ability_cooldown = 26
    ability_short_desc = "Silent steps and faster crouching for 5s."
    poster_caption = "STILL UNDER THE TABLE?"
    death_quips = ("Sebastian held his breath. Santa had time.", "Sebastian was quieter than the cookie. Briefly.")

    def activate_ability(self, player, game_world) -> tuple[bool, str]:
        player.ghost = 5
        return True, "GHOST STEP!"

    def build_accessories(self, head, body):
        _build_lofted_mesh(body, "worn scarf", (
            (.85,0,0,0,0),(.887,.246,.217,0,-.027),(.965,.235,.21,0,-.036),
            (1.017,.204,.19,0,-.03),(1.04,0,0,0,0)), self.trim)

    def modify_noise_radius(self, radius):
        return radius * self.noise_multiplier




# Written by Nick.
class Nick(PlayableCharacter):
    """Distractor with a narrower jaw, raised brows and windblown hair."""
    name, role = "Nick", "Distractor"
    tagline = "25% faster throws  /  quicker vaults"
    primary_color = (.035, .067, .106)
    hair_profile = (.10, .117, .25, .43, 0, .12, .87)
    hair_color = (.43, .285, .12)
    skin_color = (.95, .659, .457)
    bonus_ornaments = 2
    vault_duration = .34
    ratings = (.8, .6, .86)

    head_profile = (
        (-.345, 0, 0, 0, -.094), (-.326, .097, .106, 0, -.092),
        (-.281, .174, .185, 0, -.073), (-.212, .249, .245, 0, -.056),
        (-.134, .330, .297, 0, -.022), (-.043, .384, .337, 0, -.009),
        (.047, .396, .34, 0, .002), (.124, .389, .34, 0, .012),
        (.206, .350, .294, 0, .011), (.289, .271, .215, 0, .014),
        (.346, .169, .139, 0, .019), (.374, 0, 0, 0, .023),
    )


    ability_name = "POWER PITCH"
    ability_cooldown = 22
    ability_short_desc = "Your next throw stuns nearby gingerbread."
    poster_caption = "TRIED TO 1v1 SANTA."
    death_quips = ("Nick challenged Santa to a rematch. Request denied.", "Nick threw a perfect decoy. The cookie stayed.")

    def activate_ability(self, player, game_world) -> tuple[bool, str]:
        if player.power_pitch:
            return False, "PITCH ALREADY ARMED"
        player.power_pitch = True
        game_world.round.audio.play("task_tick")
        return True, "POWER PITCH ARMED"

    def modify_throw_speed(self, speed):
        return speed * 1.25

    def build_head_shape(self, head):
        def brow(point, angle):
            front = max(0, -sin(angle))
            ridge = exp(-((point.z - .122) / .073)**2)
            point.y -= .044 * front**4 * ridge
            return point

        _build_lofted_mesh(head, "face-shell", self.face_rings, self.skin, 36, shape=brow)


# Written by Dennis.
class Dennis(PlayableCharacter):
    """Hauler with a chestnut fringe and a compact pack."""
    name, role = "Dennis", "Hauler"
    tagline = "18% faster recovery  /  only 5% gift slowdown"
    primary_color = (.112, .019, .026)
    jaw_width = 1.10
    hair_profile = (-.035, .069, .29, -.32, 0, .22, .83)
    hair_color = (.124, .054, .028)
    skin_color = (.69, .347, .184)
    glasses_style = "rectangle"
    stamina_regen_multiplier = 1.18
    carry_speed_penalty = .05
    ratings = (.76, .6, .9)


    ability_name = "SECOND WIND"
    ability_cooldown = 28
    ability_short_desc = "Recover 40% stamina and carry freely for 6s."
    poster_caption = "DO NOT TOUCH HIS GIFT."
    death_quips = ("Dennis signed for a delivery from Santa.", "Dennis carried the team. A cookie filed an objection.")

    def activate_ability(self, player, game_world) -> tuple[bool, str]:
        player.stamina = min(1, player.stamina + .4)
        player.exhausted = False
        player.wind = 6
        return True, "SECOND WIND!"

    def build_zipper(self, body):
        """The pullover has no front opening."""

    def modify_carry_penalty(self, penalty):
        return min(penalty, self.carry_speed_penalty)


    def build_accessories(self, head, body):
        oval(body, (0, .257, .59), (.279, .144, .275), self.trim, 16)
        oval(body, (0, .365, .538), (.202, .075, .143), self.fabric)
        for side in SIDES:
            oval(body, (side*.233, -.137, .648), (.043, .066, .202), self.trim)


CHARACTER_CLASSES = [Paul, Seth, Sebastian, Nick, Dennis]


def create_character(name: str) -> PlayableCharacter:
    """Return a fresh character, defaulting to Paul for old save files."""
    if name == "Tnick":
        name = "Nick"
    return next((cls for cls in CHARACTER_CLASSES if cls.name == name), Paul)()

def missing_friends(chosen):
    """The selected player is the fifth member of the group."""
    return tuple(cls.name for cls in (Nick, Sebastian, Seth, Dennis, Paul) if cls.name != chosen)
