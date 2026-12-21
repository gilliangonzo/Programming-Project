# Gingerbread House — Dark Santa
## Blender character commission • Basement finale

Please build the final form of Santa for our first-person Christmas horror game. Use the enclosed the_yob.glb as your scale, pose, skeleton and animation reference. The old filename is intentional. The character is called Santa in the game.

## The moment we are designing for

Five friends are trapped beneath the house. Something has spent a week learning their voices. When Santa finally speaks, he sounds exactly like one of them. Then he asks everyone to say their names.

I want the player to see the same familiar coat and beard in the doorway and feel a second of relief. Then Santa turns toward the flashlight. His spectacles have become the brow of an iron mask, his hat hangs between two curling horns, and the bell on his chest is packed with teeth marks. He stands completely still while the bell keeps swinging.

Aim for the unsettling physical quality of a handmade Christmas figure brought to life. Keep the chunky proportions and clear shapes of the existing game. The detail should reward a close look during the capture scene and survive a grainy VHS filter.

## Three things the player must read in darkness

1. A broad, top-heavy Santa silhouette with a familiar drooping hat and big boots.
2. A matched pair of curled ram horns framing a very small, hot gaze.
3. One large, split brass sleigh bell hanging low over a blackened red coat.

Keep the outline clean enough to identify at the far end of a corridor. Check this with a black silhouette at 128 pixels tall. Keep his elbows and horns within a plausible doorway width. Give him a heavy belly, thick neck, forward shoulders and a slightly lowered head. His weight should feel real even when he is standing still.

## Head and mask — highest priority

Sculpt the underlying face first so the mask sits convincingly against the cheeks. Build the mask as a thick, hand-hammered iron shell. Show its rolled edge, recessed rivets, compressed lining and a worn leather strap that disappears beneath the hat. Preserve the round shape of Santa's old spectacles as two tarnished brass rims hammered into an angry brow. Let one rim sit a few millimeters lower, with a broken hinge still attached.

Deep inside the sockets, put two narrow ember eyes. Use a tiny pale amber center, dull orange edge and nearly black recess. Keep the brows readable when emission is disabled. In profile the eyes should sit behind the metal. Add a bent brass nose guard and a short row of crooked, aged ivory teeth beneath it. Leave a thin black gap behind the teeth. Keep the mouth completely still while the stolen voices play.

The beard is how we recognize him. Shape it into five or six large hooked clumps of old ivory wool, with a few smaller strands breaking the edge. Compress it beneath the mask. Darken the ends as if he dragged them through the boiler room. Thread a short piece of frayed red gift ribbon into one side. Keep the beard clear of the bell when he looks down.

## Horns and hat

Start each horn inside a broad reinforced socket above the temple. Push the torn felt and fur outward around the base. Sweep back around the ears, then outward and forward, curling the tapered tips inward below the cheekbones. Leave visible negative space inside each curl. Use uneven growth rings, polished ridges, dusty valleys and fine lengthwise cracks. Wrap three uneven brass repair bands around one horn. Chip the other tip to expose a lighter core. Check the underside and rear silhouette.

Keep Santa's hat recognizable from behind. Fade cranberry felt toward brown at the seams. The tip should sag between the horns and trail to one side. Give the pom-pom a flattened, matted shape and a short loose thread. Test the entire hat chain against the horns during a fast turn.

## Coat, hands and boots

Build a heavy, double-breasted winter coat with a thick folded hem, deep compression folds under the belt, stitched repairs and a scorched shoulder cape. Keep enough red in the midtones to read under cold blue lighting. Use broad clumps of dirty cream shearling around the neck and cuffs. Put soot on exposed edges, salt around the lower hem and smoother wear where the belt rubs. Keep large panels quiet so the small details have contrast.

Hang the cracked sleigh bell from a short chain that actually passes through stitched metal loops on the collar. Show the clapper through the split. Add a small brass key and five shallow tally scratches to the belt buckle, one for each missing friend. Keep the back interesting for stealth play with a diagonal sack strap, a repaired seam and a square of older unfaded red cloth under a torn patch.

The hands come close to the camera. Model individual gloved fingers, padded knuckles, seams across the palm and worn fingertips. Make the fingers articulate around a grab. Use broad boots with a stepped heel, layered sole, deep tread and buckles. Keep both soles flat against the reference ground plane. Put compacted snow in the tread.

## Color and material guide

- Cranberry wool #641D24, with deeper folds around #30161B
- Burnt charcoal #211F24 and dark leather #39251F
- Aged ivory #C5AC85 and tarnished brass #98703C
- Ember orange #FF521B reserved for the eyes

Separate materials through roughness. Wool should catch broad soft light. Horn ridges and rubbed leather should catch narrow highlights. Exposed brass should briefly flare when the flashlight moves across it. Bake small stitching, pores and scratches into normal and roughness maps. Spend geometry on silhouette, contact edges and the face. Avoid particle hair and large layers of transparent fur.

## Transformation and animation

The game already stages a transformation. Please keep the normal Santa intact and make the dark costume modular on the same armature. Supply individually named mask, eyes, horn L/R, mantle, chain and bell objects. The head pieces should follow head, the mantle should follow chest, and the bell needs a pivot at its hanging loop. Hide horn roots inside the head covering at every angle. If possible, divide the horns into overlapping growth sections or provide a growth shape key and a fully formed fallback mesh.

For the reveal, the coat darkens first, the mantle drops into place, the glasses disappear behind the iron brow, then the horns curl outward a fraction of a second apart. The eyes are the final beat. Hold still for half a second before the first step. Supply a Blender preview of this timing so we can match it in code.

Preserve the five existing in-place actions and their exact lowercase names. If polishing animation, keep the original clip lengths and foot-contact timing as the reference.

- idle — slow belly breathing, a slight head adjustment toward a sound, delayed beard and bell movement.
- walk — two deliberate planted steps per cycle. Let the hips settle onto the loaded boot before the opposite heel lifts.
- chase — two faster contacts, shoulders leading, chin locked toward the target. The coat trails and the bell kicks forward as he stops.
- stun — throw the head off axis, stagger through the shoulders, catch the weight on one bent knee and recover with the eyes leading.
- attack — wind one shoulder back, reach toward the lens with spread fingers, close the grip, then pull inward. Check foreshortening in a first-person camera.

## Technical handoff

The game uses Panda3D with simplepbr. Import the supplied GLB into a clean Blender scene and keep a locked reference collection. Match the bind pose, unit scale, origin, bone axes, hierarchy and forward direction. In the engine the face points along +Y and Z is up. Verify the GLB by round-tripping it alongside the original. Avoid a second manual axis conversion.

The loader normalizes the original to 1.95 m and scales the basement version by 1.15, approximately 2.24 m. Do not bake that extra scale into the model. Keep the boot-to-crown measurement and horn height documented so we can compensate if the new bounds change the scale.

Preserve the source skeleton, including root, hips, belly, spine, chest, neck, head, beard, hat1 through hat4, finger chains, foot.L, foot.R, toe.L and toe.R. Retain Yob_Body, Yob_Glasses, Yob_Lenses and Yob_Eyes on the normal variant. These are internal identifiers used in code. Do not rename them to Santa. The current game builds its own dark mask and horns at runtime. We will disable those parts in code when integrating your custom costume. Please do not overwrite the original file.

Suggested budgets for this project, flexible after testing on integrated graphics

- Aim for 35–55k triangles for the complete visible hero model. Include a 15–25k distance version if practical.
- Aim for two 2048px texture sets, one for the head and horns and one for the outfit. Use standard glTF metallic-roughness materials, tangent-space normals and a small emission mask.
- Bake procedural materials, cloth and secondary motion. Keep at most four normalized bone influences per vertex. Use clean deformation loops around shoulders, elbows, fingers, hips and knees.
- Check for inverted normals, unweighted vertices, unsupported shader nodes, detached accessories, double transforms and foot sliding. Export baked actions with a stationary root, embedded textures and no scene lights or cameras.

## Please send back

1. A silhouette sheet with front, side, back and three-quarter views before detailed sculpting.
2. The organized .blend with packed textures, reference collection and editable rig.
3. DarkSanta.glb with the final costume, plus the modular transformation parts and any separate animation exports.
4. A turntable and a short clip of the transformation and five actions. Include a view from a crouched player's eye height under a single flashlight.
5. A note listing triangles, materials, texture sizes, animation lengths, any new bones and the names of the parts we need to toggle.

The final test is to turn off the glowing eyes and most of the lights. I should still recognize Santa immediately, and I should still be afraid to go through that doorway.
