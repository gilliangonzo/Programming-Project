"""Shared station hardware, modeled in local space facing -Y."""
from math import cos, sin, tau

from entities.characters import _build_swept_tube as tube
from graphics.geometry import box_mesh as box
from graphics.geometry import oval, rod, surface, turn

BRASS = surface("burnished trim", (.68,.35,.095), .28, metallic=.68, emission=(.068,.028,.006))
STEEL = surface("steel enamel", (.07,.134,.146), .33, metallic=.32, emission=(.009,.016,.017))
RUBBER = surface("ebonite", (.012,.018,.024), .51)
IVORY = surface("porcelain", (.8,.69,.47), .24, emission=(.09,.071,.043))
CABLE = [surface("insulation", c, .29, emission=tuple(.28*v for v in c))
         for c in ((.87,.04,.025),(.01,.53,.82),(.96,.55,.028))]
OFF = surface("standby", (.51,.04,.02), .2, emission=(1.4,.045,.012))
ON = surface("online", (.02,.52,.23), .17, emission=(.03,2,.7))


def disc(p, x, y, z, radius, material, thickness=.016):
    return rod(p,(x,y,z),(x,y-thickness,z),radius,material,n=20)


def enclosure(p, w, h):
    box(p,"iron",(0,.038,0),(w,.126,h),STEEL)
    box(p,"trim",(0,-.028,0),(w-.036,.012,h-.036),BRASS)
    box(p,"backing",(0,-.038,0),(w-.048,.012,h-.048),RUBBER)
    for i in (-1,1):
        for j in (-1,1):
            x,z = i*(w/2-.047),j*(h/2-.047)
            disc(p,x,-.045,z,.015,BRASS,.008)
            box(p,"slot",(x,-.054,z),(.02,.003,.004),RUBBER).set_r(i*j*34)


def relays(parent, live, location, size=1):
    p = parent.attach_new_node("relay cabinet")
    moving = live.attach_new_node("isolation switches")
    for node in (p,moving):
        node.set_pos(*location)
        node.set_scale(size)
    enclosure(p,.72,.82)
    fuses = []
    for i,x in enumerate((-.19,0,.19)):
        box(p,"recess",(x,-.052,.024),(.166,.022,.3),STEEL)
        box(p,"track",(x,-.068,0),(.068,.018,.176),RUBBER)
        disc(p,x,-.052,.218,.051,BRASS)
        disc(p,x,-.068,.218,.042,RUBBER)
        lamp = oval(moving,(x,-.087,.218),(.032,.018,.032),OFF,16)
        lever = moving.attach_new_node("knife switch")
        lever.set_pos(x,-.084,0)
        rod(lever,(0,0,0),(0,-.061,0),.017,BRASS)
        rod(lever,(-.048,-.063,0),(.048,-.063,0),.022,IVORY,n=12)
        lever.flatten_strong()
        fuses.append((lever,lamp))
        for sign in (-1,1):
            z = .315 if sign==1 else -.203
            disc(p,x,-.051,z,.032,IVORY)
            disc(p,x,-.067,z,.021,BRASS)
            disc(p,x,-.084,z,.011,CABLE[i])
        path = [(x,-.09,-.203),(x,-.13,-.226),(x+.009,-.15,-.267),
                (x+.034,-.138,-.303),(x+.042,-.09,-.344)]
        disc(p,x+.042,-.047,-.344,.024,BRASS,.043)
        tube(p,"jumper",path,.012,CABLE[i])
        for s in (-1,1):
            for k in range(3):
                box(p,"louver",(x+s*.055,-.06,.294+k*.022),(.037,.017,.009),STEEL)
    return fuses


def gauge(parent, live, location):
    p = parent.attach_new_node("pressure gauge")
    p.set_pos(*location)
    p.set_h(180)
    rod(p,(0,.01,-.235),(0,.01,0),.033,BRASS)
    for y,r,m in ((0,.17,STEEL),(-.018,.152,BRASS),(-.036,.132,IVORY)):
        disc(p,0,y,0,r,m,.019)
    for i in range(25):
        a = (i-12)*tau/32
        mark = box(p,"scale",(.108*sin(a),-.059,.108*cos(a)),(.006,.005,.029 if i%3==0 else .015),
                   CABLE[0] if i>19 else RUBBER)
        mark.set_r(a*360/tau)
    needle = live.attach_new_node("pressure needle")
    needle.set_pos(*location)
    needle.set_h(180)
    rod(needle,(0,-.063,0),(0,-.063,.094),.009,CABLE[0],.002)
    disc(p,0,-.065,0,.016,BRASS)
    return needle


def lock(parent, live, x, y):
    p = parent.attach_new_node("padlock")
    p.set_pos(x,y,1.23)
    p.set_h(180)
    enclosure(p,.96,.395)
    for i in range(11):
        a = (i-5)*.124
        link = turn(p,(a,0,.27+.42*a*a),[(-.016,.053),(-.016,.081),(.016,.081),
                    (.016,.053),(-.016,.053)],BRASS,16)
        link.set_p(90 if i%2 else 35)
        link.set_sx(1.37)
    moving = live.attach_new_node("combination")
    moving.set_pos(x,y,1.23)
    moving.set_h(180)
    pins = []
    for dx in (-.28,0,.28):
        disc(p,dx,-.055,0,.124,BRASS)
        disc(p,dx,-.071,0,.105,STEEL)
        pin = moving.attach_new_node("pin")
        pin.set_pos(dx,-.094,0)
        box(pin,"index",(0,0,.052),(.02,.015,.077),IVORY)
        pins.append(pin)
    return pins


def winch(parent, live, x, y):
    for s in (-1,1):
        rod(parent,(x+s*.4,y,1.6),(x+s*.48,y,1.6),.268,STEEL,n=24)
        box(parent,"bearing",(x+s*.46,y,1.47),(.107,.22,.34),BRASS)
    for i in range(-11,12):
        rod(parent,(x+.033*i-.014,y,1.6),(x+.033*i+.014,y,1.6),.181,RUBBER,n=24)
    rod(parent,(x-.64,y,1.6),(x+.64,y,1.6),.084,BRASS)
    crank = live.attach_new_node("crank handle")
    crank.set_pos(x+.63,y,1.6)
    rod(crank,(0,0,0),(0,-.205,.205),.038,STEEL)
    rod(crank,(0,-.205,.205),(.18,-.205,.205),.04,CABLE[0])
    for dx in (.02,.16):
        rod(crank,(dx,-.205,.205),(dx+.012,-.205,.205),.044,BRASS)
    crank.flatten_strong()
    return crank
