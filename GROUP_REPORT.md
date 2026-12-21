# Gingerbread House | Group project report

**Draft for group review.** Confirm the contribution table and replace the learning prompts with the team's own explanations before submitting.

## Game and development plan

Gingerbread House is a Python escape game built with Panda3D and AI assistance. The player searches a house, crosses the snowy grounds and restarts a basement lift to rescue four friends. Santa can end a run by catching the player. Gingerbread guards can raise an alarm or take health. A failed attempt lets the player retry the level.

The central design decision was to make noise both a danger and a tool. Throwing an ornament draws Santa away from a doorway. Eating a gingerbread guard restores health and stamina but makes an audible crunch. The player has to choose when the risk is worth taking.

The [commit history](https://github.com/gilliangonzo/Programming-Project/commits/feat/Revamp/) shows the floor plan and movement came before enemies, tasks, character selection and later levels. The assignment suggests a two-to-three-hour build. This game grew across multiple iterations. The team should identify which work happened during the assigned session and which features were later additions.

## Who worked on what · 6 points

The repository lists five accounts with access. The account associations below are provisional. Git records who pushed a change, which may differ from who wrote a class.

| Member or account | Lead responsibility | Python class and file | Feature evidence |
|---|---|---|---|
| gilliangonzo | Confirm | Confirm | Integrated releases and gameplay changes |
| Seb · Sebas82935 | Confirm | Confirm | Add feature and method |
| Dennis · denbur28 | Confirm | Confirm | Add feature and method |
| Nick · nickbab112 | Confirm | Confirm | [Rigged enemy and modular Dark Santa assets](assets/models/dark_santa/HANDOFF.md). Identify Python work separately. |
| Seth · settra28-sketch | Confirm | Confirm | Add feature and method |

Record the actual project manager, game designer, lead coder, lead tester and report lead. Put each person's name in a Python comment immediately above their own class. Include one method they edited and what they changed.

## Challenges · 4 points

**Making stealth fair.** At the foyer the player must distract Santa. Running out of ornaments after completing the tasks could leave the player without a clear route. The game provides a replacement and directs the player toward the glass distraction. The [packaged-build check](windows_game.py) deliberately sets the ornament count to zero and tests the exit.

**Keeping the transformation readable.** The first version showed the costume change too quickly. The new [cellar scene](systems/basement.py) gives the transformation 32 seconds. The camera follows the face, cuts to the floating boots and holds on the eyes before the shockwave. [Watch the rendered scene](_tmp_renders/The-Fifth-Voice.mp4).

## Debugging · 8 points

| Problem | Cause | How it was found | Fix and check |
|---|---|---|---|
| Santa stayed at the exit after an ornament hit. | Stun recovery lost the glass distraction. | Reproduced the problem by throwing at the guard after finishing all tasks. | [Enemy logic](entities/yob.py) remembers the distraction. The release test checks for a stun, an open route and a transition to the escape scene. |
| The left sleeve pointed away from the wrist. | The copied cuff already contained the right arm's orientation. | Compared frames of pickup and both bites. | [Hand.make_cuff](entities/hand.py) builds the sleeve in wrist space. Each arm then aims independently. Reviewed the [revised animation](_tmp_renders/Dark-Santa-v023.mp4). |
| Menu tests opened the wrong page after Credits was added. | The test relied on a position in the list of every button. | The Help visibility assertion failed and the character preview had no model. | [The navigation test](verify.py) uses the home menu's button list. Rechecked Help, character selection and return to the menu. |

## What AI did well · 4 points

- A real prompt was “can you make it so you dont have to fill up the whole wiring”. AI helped translate this into a rule in [Circuit.solved](systems/circuit.py). The expression `all(self.connected(wire_index) for wire_index in range(3))` checks every pair without requiring every square. The wiring test covers all eight layouts.
- AI helped turn a hard-to-repeat interaction into a test. [check_cookie](class_demo.py) positions a stunned guard, sends two rapid inputs, then advances the animation across the second bite in one long frame. Assertions check that healing happens only on the correct bite.

## Where AI fell short · 4 points

- The initial hand used a tapered shape and a mitten. The player noticed that it looked withered next to the flashlight hand. Reusing the same skin, finger construction and woven cuff produced a more consistent grip.
- AI initially treated the transformation as a camera and impact effect. Watching it in motion exposed how quickly the costume appeared. The group requested a slower power-up. The revised [skeletal animation](graphics/awakening.py) gives each horn a separate growth interval and moves the arms and fingers throughout the buildup.
- The Colab preview displayed rendered output but did not provide interactive keyboard and mouse gameplay. The playable demo uses Windows.

## New concepts · 4 points

Replace these prompts with the group's own explanations and examples.

1. In [Circuit.touch](systems/circuit.py), why does a fast straight drag need a loop? Trace a drag across three contacts, including what happens if another wire blocks the middle contact.
2. In [Snack.update](systems/snack.py), explain why checking whether the timer crossed a bite time is safer than comparing floating-point values for equality. Describe an example from the demo.
3. Explain how an attribute on your own class changes during a turn or frame and which other object uses the new value.

## Test, release and maintenance

Run `python class_demo.py` from the repository root after installing dependencies. The offscreen checks passed for all eight wiring layouts, campaign grades and settings, loading all three levels, and pickup, double-press protection, healing and cleanup. This is a smoke test. A live demonstration still needs a keyboard, mouse and a supported graphics driver.

For the demo, run `python main.py`, choose a character and demonstrate a short wiring path and a glass distraction. The [Windows playtest](https://github.com/gilliangonzo/Programming-Project/releases/tag/v0.2.4) is also available. A future improvement would be to benchmark crowded chase scenes on the school's target hardware before choosing a graphics preset.
