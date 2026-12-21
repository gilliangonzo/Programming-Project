"""First-person gingerbread capture and two-bite animation."""

from math import sin, pi
from entities.rig import Rig, dough
from entities.player import smooth
from graphics.geometry import oval
from panda3d.core import BitMask32, DepthOffsetAttrib, Point3
from systems.navigation import clear_view


class Snack:
    """Keep a captured cookie out of enemy AI until the level resets."""

    def __init__(self, stage):
        """Keep one interaction per stage so retries cannot inherit held food."""
        self.stage = stage
        self.root = None

    def clear(self):
        """Detach the hand and crumbs before changing scenes."""
        if self.root is not None:
            self.root.remove_node()
            self.root = self.rig = self.crumbs = self.wrist = self.cuff = None

    def target(self):
        """Check range, direction and walls before allowing a stealth grab."""
        stage = self.stage
        player = stage.game.player
        player_position = player.body.get_pos()
        forward = player.view.get_quat(stage.game.render).get_forward()
        for enemy in stage.active:
            if enemy is stage.yob:
                continue
            enemy_position = enemy.node.get_pos()
            gap = enemy_position - player_position
            if gap.length() > 1.65 or forward.dot(gap) < 0.35 * gap.length():
                continue
            if not clear_view(
                stage.game.floor.collision.bounds,
                (*player_position.xy, player.eye),
                (*enemy_position.xy, 0.63),
            ):
                continue
            return enemy, bool(
                enemy.stun
                or enemy.alarm_pause
                or enemy.node.get_quat().get_forward().dot(gap) > 0
            )
        return None, False

    def press(self):
        """Separate pickup and eating so the player chooses when to make noise."""
        stage = self.stage
        game = stage.game
        player = game.player
        if (
            stage.finished
            or stage.tasks.active
            or player.is_hidden
            or game.ledger.opened
        ):
            return
        if self.root is not None:
            if self.age >= 0.32 and self.bite is None:
                self.bite = 0
            return
        enemy, ready = self.target()
        if not ready:
            player.toast = (
                "Sneak behind it or wait for its alarm"
                if enemy
                else "Get closer to a gingerbread man"
            )
            player.toast_time = 1.4
            return
        self.capture(enemy)

    def capture(self, enemy):
        """Replace the moving enemy with a camera-local model for the close-up."""
        stage = self.stage
        game = stage.game
        player = game.player
        stage.active.remove(enemy)
        enemy.node.hide()
        self.age, self.bite = 0, None
        self.root = game.camera.attach_new_node("caught cookie")
        self.root.set_scale(0.215)
        self.root.hide(BitMask32.bit(2))
        self.root.set_attrib(DepthOffsetAttrib.make(0, 0, 0.065))
        self.root.set_bin("fixed", 5)
        self.root.set_light_off(game.lighting.flashlight, 5)
        self.root.set_shader(player.hand.node.get_shader(), 1)
        self.root.set_shader_input("torchBounce", 0.52)
        self.rig = Rig(self.root, False)
        self.rig.body.set_h(180)
        self.wrist, self.cuff = player.hand.cookie_grip(self.root)
        self.crumbs = [
            oval(self.root, (0, 0, 0), (0.019, 0.014, 0.023), dough, 6)
            for _ in range(12)
        ]
        stage.audio.play("cloth", volume=0.65)
        self.update(0)

    def update(self, dt):
        """Advance bites by elapsed time so slow frames cannot skip a reward."""
        stage = self.stage
        game = stage.game
        player = game.player
        if self.root is None:
            if not stage.tasks.active and not player.is_hidden and not game.dive.phase:
                enemy, ready = self.target()
                if enemy:
                    stage.tasks.prompt = (
                        "[Z] Grab gingerbread"
                        if ready
                        else "Grab from behind or during its alarm [Z]"
                    )
            return
        if stage.tasks.active or game.dive.phase:
            self.root.hide()
            return
        self.root.show()
        self.root.set_shader_input("torchBounce", 0.52 if player.flashlight_on else 0.0)
        self.age += dt
        elapsed = self.age
        rig = self.rig
        lift = smooth(min(1, elapsed / 0.34))
        pull = 0
        bite_time = -1
        if self.bite is None:
            if not stage.tasks.prompt.startswith("[E]"):
                stage.tasks.prompt = "[Z] Eat gingerbread   /   Loud crunch"
        else:
            old = self.bite
            self.bite += dt
            bite_time = self.bite
            for i, beat in enumerate((0.29, 0.87)):
                if old < beat <= bite_time:
                    rig.head.hide() if not i else rig.body.hide()
                    stage.audio.play("glass_crunch", volume=0.46, pitch=1.38 - i * 0.23)
                    stage.audio.play("cloth", volume=0.35, pitch=0.8)
                    stage.noise.emit_noise(player.body.get_pos(), 12)
                    if i:
                        player.hp = min(2, player.hp + 1)
                        player.stamina, player.exhausted = 1.0, False
                        player.toast, player.toast_time = (
                            "Full stamina  /  Health restored",
                            1.6,
                        )
            if bite_time >= 1.26:
                self.clear()
                return
            pull = (
                sin(pi * min(1, bite_time / 0.58)) ** 2
                if bite_time < 0.58
                else smooth(min(1, (bite_time - 0.58) / 0.29))
            )
        self.animate(elapsed, bite_time, lift, pull)

    def animate(self, elapsed, bite_time, lift, pull):
        """Keep the wrist aimed at the elbow while the cookie moves toward the lens."""
        game = self.stage.game
        rig = self.rig
        drop = smooth(max(0, (bite_time - 0.87) / 0.39))
        # Dip the bite just below the lens so the missing piece is revealed on recoil.
        mouth = max(
            0, 1 - abs(bite_time - 0.29) / 0.15, 1 - abs(bite_time - 0.87) / 0.15
        )
        dip = smooth(mouth) * (0.17 if bite_time < 0.58 else 0.115)
        self.root.set_pos(
            -0.182 + 0.143 * pull,
            0.49 - 0.23 * pull,
            -0.181
            - 0.24 * (1 - lift)
            + 0.006 * sin(5 * elapsed)
            + 0.046 * pull
            - 0.22 * drop
            - dip,
        )
        self.root.set_hpr(
            -9 + 12 * pull, 8 - 25 * pull, -9 + 17 * pull + 3 * sin(7 * elapsed)
        )
        # Keep the elbow below the lens as the wrist travels towards the mouth.
        elbow = Point3(-0.30, 0.04, -0.37)
        self.wrist.look_at(
            self.wrist.get_parent().get_relative_point(game.camera, elbow)
        )
        self.cuff.set_pos(self.root, self.wrist.get_pos(self.root))
        self.cuff.look_at(self.root.get_relative_point(game.camera, elbow))
        self.cuff.set_sy(
            max(1, (self.cuff.get_pos(game.camera) - elbow).length() / 0.24) / 0.215
        )
        rig.head.set_r(18 * sin(15 * elapsed))
        rig.head.set_h(21 * sin(8 * elapsed))
        for i, limb in enumerate(rig.limbs):
            limb.set_p(46 * sin(23 * elapsed + i * 2))
            limb.set_r(22 * sin(18 * elapsed + i * pi / 2))
        for i, crumb in enumerate(self.crumbs):
            age = bite_time - (0.87 if bite_time >= 0.87 else 0.29)
            if 0 <= age < 0.35:
                crumb.show()
                crumb.set_pos(
                    sin(i * 7) * age * 1.5,
                    0.03 + i * 0.009,
                    (0.72 if bite_time < 0.87 else 0.45) + age * (i * 0.16 - 5 * age),
                )
            else:
                crumb.hide()
