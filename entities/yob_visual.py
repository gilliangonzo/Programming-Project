from math import exp, sin

from direct.actor.Actor import Actor
from gltf._converter import Converter
from gltf.parseutils import parse_gltf_file
from panda3d.core import BitMask32, Material, NodePath, TransparencyAttrib, Vec4


class YobVisual:
    HEIGHT = 1.95
    YAW = 0  # The lenses and belt buckle face +Y, the direction NodePath.look_at uses.
    CLIPS = {
        "idle": ("idle",),
        "walk": ("walk",),
        "chase": ("chase", "run"),
        "stun": ("stun",),
        "attack": ("attack",),
    }

    def __init__(self, path, parent, chase_speed):
        self.chase_speed = chase_speed
        # Blender may omit the optional nodes list for unused, empty scenes.
        # panda3d-gltf currently expects that list even when loading another scene.
        document = parse_gltf_file(str(path))
        for scene in document.get("scenes", ()):
            scene.setdefault("nodes", [])
        converter = Converter(str(path))
        converter.update(document)
        mesh = NodePath(converter.active_scene.node())
        bounds = mesh.get_tight_bounds()
        if not bounds or bounds[1].z - bounds[0].z < 1e-5:
            raise ValueError("Yob model has no measurable height")
        low, high = self.raw_bounds = bounds
        scale = self.HEIGHT / (high.z - low.z)
        self.path = path
        self.motion = NodePath("yob-visual")
        self.alignment = self.motion.attach_new_node("yob-model-alignment")
        self.alignment.set_h(self.YAW)
        self.alignment.set_scale(scale)
        self.actor = Actor(mesh) if document.get("skins") else None
        self.model = self.actor if self.actor is not None else mesh
        self.model.reparent_to(self.alignment)
        self.model.set_pos(-(low.x + high.x) / 2, 0, -low.z)
        self.animations = tuple(sorted(self.actor.get_anim_names())) if self.actor else ()
        by_name = {name.casefold(): name for name in self.animations}
        self.clips = {
            state: next((by_name[alias] for alias in aliases if alias in by_name), None)
            for state, aliases in self.CLIPS.items()
        }
        if self.actor:
            self.actor.set_blend(animBlend=True, frameBlend=True)
            self.actor.set_lod_animation(18, 7, 1 / 24)
        for lens in self.model.find_all_matches("**/Yob_Lenses/+GeomNode"):
            # Retain the glTF's 16% alpha and low roughness. The glass should
            # neither write over the eyes in depth nor cast an opaque shadow.
            lens.set_transparency(TransparencyAttrib.M_alpha)
            lens.set_depth_write(False)
            lens.hide(BitMask32.bit(2))
        self.eyes = self.model.find("**/Yob_Eyes/+GeomNode")
        if self.eyes:
            self.eye_material = Material(self.eyes.find_material("*"))
            self.eye_emission = Vec4(self.eye_material.get_emission())
            self.eyes.set_material(self.eye_material, 1)
        self.glint = 0
        # Two planted steps per cycle in the embedded walk and chase clips.
        self.cycle_times = {
            "walk": self.actor.get_duration(self.clips["walk"]) if self.clips["walk"] else 4 / 3,
            "chase": self.actor.get_duration(self.clips["chase"]) if self.clips["chase"] else 2 / 3,
        }
        self.motion.reparent_to(parent)
        self.weights = {}
        self.rates = {}
        self.frozen = False
        self.current = None

    def reset(self):
        self.motion.set_pos_hpr(0, 0, 0, 0, 0, 0)
        self.frozen = False
        for clip in self.weights:
            self.actor.set_control_effect(clip, 0)
            self.actor.stop(clip)
        self.current = None
        self.weights.clear()
        self.rates.clear()
        self.update(0, "idle", 0, 0, 0, 1, immediate=True)

    def reference_speed(self, state, stride):
        cycle = "chase" if state == "chase" and self.clips["chase"] else "walk"
        return 2 * stride / self.cycle_times[cycle]

    def freeze(self, frozen):
        self.frozen = frozen
        for clip, rate in self.rates.items():
            self.actor.set_play_rate(0 if frozen else rate, clip)

    @property
    def attack_duration(self):
        clip = self.clips["attack"]
        return self.actor.get_duration(clip) if clip else 0.55

    def update(self, dt, state, phase, elapsed, speed, normal_speed, *, immediate=False, reach=0,
               rushing=False):
        clip = self.clips[state]
        if not clip and state == "chase":
            clip = self.clips["walk"]
        if not clip:
            clip = self.clips["idle"]
        blend = 1 if immediate else 1 - exp(-dt / 0.065)
        if clip != self.current:
            self.current = clip
            if clip:
                if state == "attack":
                    self.actor.play(clip)
                else:
                    self.actor.loop(clip, restart=clip not in self.weights)
                if clip not in self.weights:
                    self.actor.set_control_effect(clip, 0)
                    self.weights[clip] = 0.0
        if clip:
            rate = speed / normal_speed if state in ("walk", "chase") and clip != self.clips["idle"] else 1
            self.rates[clip] = rate
            self.actor.set_play_rate(0 if self.frozen else rate, clip)
        for name, weight in list(self.weights.items()):
            target = int(name == clip)
            if target == weight:
                continue
            updated = weight + (target - weight) * blend
            if name != clip and updated < 0.005:
                self.actor.set_control_effect(name, 0)
                self.actor.stop(name)
                del self.weights[name]
                del self.rates[name]
            else:
                if target and updated > 0.995:
                    updated = 1.0
                self.actor.set_control_effect(name, updated)
                self.weights[name] = updated

        # An unanimated state retains a grounded visual pose without moving the AI root.
        x = y = z = heading = pitch = roll = 0
        if state == "chase":
            drive = min(1, speed / self.chase_speed)
            swing = sin(phase)
            heading = 8 * swing * drive
            roll = 6 * swing * drive
            z = .033 * swing**2 * drive
            y = .105 * reach * drive
            pitch = -(14 + 4 * reach) * drive
            if rushing:
                pitch -= 9
                roll += 11
        elif not self.clips[state]:
            if state == "walk":
                swing = sin(phase)
                x, z, roll = 0.035 * swing, 0.038 * abs(swing), 4 * swing
                pitch = -2
            elif state == "stun":
                x, pitch, roll = 0.022 * sin(elapsed * 48), -7, 6 * sin(elapsed * 52)
            elif state == "attack":
                lunge = sin(min(1, elapsed / self.attack_duration) * 3.14159)
                y, pitch = 0.22 * lunge, -12 * lunge
        if self.eyes:
            target = 2.6 if rushing or state == "attack" else float(state == "chase")
            self.glint += (target - self.glint) * blend
            self.eye_material.set_emission(
                self.eye_emission + Vec4(1.05, .045, .015, 0) * self.glint
            )
        goal = (x, y, z, heading, pitch, roll)
        values = (*self.motion.get_pos(), *self.motion.get_hpr())
        if any(values) or any(goal):
            self.motion.set_pos_hpr(*(
                value + (target - value) * blend for value, target in zip(values, goal)
            ))
