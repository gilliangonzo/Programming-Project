from math import exp, sin

from direct.actor.Actor import Actor
from gltf._converter import Converter
from gltf.parseutils import parse_gltf_file
from panda3d.core import BitMask32, NodePath, TransparencyAttrib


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

    def __init__(self, path, parent):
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
        self.motion.reparent_to(parent)
        self.weights = {}
        self.current = None

    def reset(self):
        self.motion.set_pos_hpr(0, 0, 0, 0, 0, 0)
        for clip in self.weights:
            self.actor.set_control_effect(clip, 0)
            self.actor.stop(clip)
        self.current = None
        self.weights.clear()
        self.update(0, "idle", 0, 0, 0, 1, immediate=True)

    @property
    def attack_duration(self):
        clip = self.clips["attack"]
        return self.actor.get_duration(clip) if clip else 0.55

    def update(self, dt, state, phase, elapsed, speed, normal_speed, *, immediate=False):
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
            rate = max(0.35, min(2.2, speed / normal_speed)) if state in ("walk", "chase") else 1
            self.actor.set_play_rate(rate, clip)
        for name, weight in list(self.weights.items()):
            target = int(name == clip)
            if target == weight:
                continue
            updated = weight + (target - weight) * blend
            if name != clip and updated < 0.005:
                self.actor.set_control_effect(name, 0)
                self.actor.stop(name)
                del self.weights[name]
            else:
                if target and updated > 0.995:
                    updated = 1.0
                self.actor.set_control_effect(name, updated)
                self.weights[name] = updated

        # An unanimated state retains a grounded visual pose without moving the AI root.
        x = y = z = pitch = roll = 0
        if not self.clips[state]:
            if state in ("walk", "chase"):
                swing = sin(phase)
                x, z, roll = 0.035 * swing, 0.038 * abs(swing), 4 * swing
                pitch = -9 if state == "chase" else -2
            elif state == "stun":
                x, pitch, roll = 0.022 * sin(elapsed * 48), -7, 6 * sin(elapsed * 52)
            elif state == "attack":
                lunge = sin(min(1, elapsed / self.attack_duration) * 3.14159)
                y, pitch = 0.22 * lunge, -12 * lunge
        goal = (x, y, z, 0, pitch, roll)
        values = (*self.motion.get_pos(), *self.motion.get_hpr())
        if any(values) or any(goal):
            self.motion.set_pos_hpr(*(
                value + (target - value) * blend for value, target in zip(values, goal)
            ))
