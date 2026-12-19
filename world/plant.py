"""Coal lift, steam plant and wayfinding. Built once into the cellar batches."""
from math import cos, sin, tau

from graphics.geometry import box_mesh as box, oval, rod, surface
from world.hardware import BRASS, IVORY, RUBBER, STEEL, disc

COPPER = surface("copper",(.49,.185,.079),.34,metallic=.65)
RUST = surface("oxide paint",(.28,.058,.027),.62)
TEAL = surface("blue enamel",(.034,.127,.163),.49)
CREAM = surface("safety paint",(.88,.67,.38),.59,emission=(.16,.092,.026))
INK = surface("coal",(.019,.023,.031),.89)


def plate(parent, text, pos, width, color, lettering, h=0):
    sign = parent.attach_new_node(text)
    sign.set_pos_hpr(*pos,h,0,0)
    box(sign,"brass edge",(0,0,0),(width,.084,.52),BRASS)
    box(sign,"enamel",(0,-.046,0),(width-.056,.018,.456),color)
    for side in (-1,1):
        disc(sign,side*(width/2-.087),-.061,0,.022,IVORY)
    lettering(sign,text,(0,-.061,-.083),min(.224,(width-.23)/(.69*len(text))),(1,.84,.58,1))


def lift(p, wood, lamp, lettering):
    box(p,"lift deck",(0,2.8,.025),(4.77,1.3,.05),wood)
    box(p,"lintel",(0,3.17,3.01),(5,.82,1.02),STEEL)
    box(p,"canopy",(0,2.65,3.62),(5.08,2.1,.19),RUBBER)
    for i in range(13):
        box(p,"cage lining",((i-6)*.34,2.216,1.42),(.329,.07,2.78),wood)
    for z in (.26,.79,2.24,2.55):
        box(p,"lining strap",(0,2.275,z),(4.69,.052,.081),BRASS)
    for z in (.12,2.48,3.49):
        box(p,"sill",(0,3.51,z),(4.96,.16,.081),COPPER)
        for i in range(-9,10):
            disc(p,i*.25,3.6,z,.022,BRASS)
    for side in (-1,1):
        x = side*2.32
        box(p,"cage end",(x,2.73,1.76),(.18,1.56,3.52),STEEL)
        for z in (.22,1.86,2.44,3.32):
            box(p,"strapping",(x,2.74,z),(.25,1.62,.082),BRASS)
        for direction in (-1,1):
            rod(p,(x+side*.113,2.1,1.03+direction*.75),
                (x+side*.113,3.38,1.03-direction*.75),.052,COPPER)
        box(p,"hoist rail",(x,3.51,2.24),(.31,.29,4.48),RUBBER)
        box(p,"track",(x,3.67,2.24),(.132,.04,4.48),BRASS)
        for i in range(18):
            box(p,"rack",(x,3.7,.18+.25*i),(.161,.06,.047),STEEL)
        disc(p,side*1.81,3.72,2.99,.195,BRASS,.125)
        oval(p,(side*1.81,3.74,2.99),(.128,.08,.128),lamp)
    plate(p,"COAL LIFT   /   05",(0,3.65,3),3.04,RUST,lettering,180)
    for i in range(-8,9):
        box(p,"threshold",(i*.24,3.81,.009),(.14,.41,.012),CREAM).set_h(-23)


def boiler(p,x,y,hot,light):
    # Pressure vessel foot, recessed furnace door and a bolted inspection hatch.
    mount = p.attach_new_node("boiler fittings")
    mount.set_pos(x,y,0)
    rod(mount,(0,0,.025),(0,0,.22),1.11,INK,1.06,20)
    for side in (-1,1):
        a = side*.81
        rod(mount,(a,-.76,.3),(a,-.76,2.84),.071,COPPER,n=12)
        for z in (.35,1.63,2.79):
            rod(mount,(a,-.76,z),(a,-.76,z+.086),.11,BRASS,n=12)
    box(mount,"vent frame",(0,-1.024,.85),(.85,.096,.94),BRASS)
    box(mount,"firebox",(0,-1.08,.85),(.765,.024,.846),RUBBER)
    for i in range(6):
        box(mount,"grille",(0,-1.098,.56+.113*i),(.61,.024,.049),light)
    for z in (.44,1.25):
        for s in (-1,1):
            disc(mount,s*.375,-1.08,z,.026,IVORY)
    for r,d,mat in ((.514,-1.008,COPPER),(.443,-1.05,INK),(.381,-1.07,IVORY)):
        disc(mount,0,d,2.22,r,mat,.056)
    for i in range(24):
        a = tau*i/24
        if i%2 == 0:
            disc(mount,.478*sin(a),-1.08,2.22+.478*cos(a),.027,BRASS)
        if 10<i<15:
            continue
        box(mount,"graduation",(.323*sin(a),-1.142,2.22+.323*cos(a)),(.022,.014,.082 if i%3==0 else .043),
            RUST if 4<=i<=9 else RUBBER).set_r(a*360/tau)
    rod(mount,(0,-1.152,2.22),(.243 if hot else -.194,-1.152,2.39),.032,RUST,.007)
    disc(mount,0,-1.166,2.22,.052,STEEL)


def carts(cellar):
    # Asymmetric cover in the approach aisles. The tall end breaks sight lines.
    p = cellar.visuals
    for x,y,h in ((-8.65,3.24,0),(8.94,8.8,90),(-5.25,23.86,0)):
        cart = p.attach_new_node("coal tender")
        cart.set_pos_hpr(x,y,0,h,0,0)
        cellar.collision.add_box((x,y,.85),(1.37,2.3,1.7) if h else (2.3,1.37,1.7))
        box(cart,"tub",(0,0,.91),(2.23,1.31,1.11),TEAL)
        for z in (.38,1.41):
            box(cart,"lip",(0,0,z),(2.29,1.38,.105),COPPER)
        for dx in (-.95,0,.95):
            box(cart,"brace",(dx,0,.91),(.084,1.38,1.14),RUBBER)
        for s in (-1,1):
            for dx in (-.71,.71):
                disc(cart,dx,s*.63+.062,.235,.227,INK,.124)
                disc(cart,dx,s*.63+.08,.235,.11,BRASS,.16)
        for i in range(12):
            oval(cart,((i%4-1.5)*.49,(i//4-1)*.36,1.46),(.32,.25,.18+.104*sin(7*i)),INK,6)


def routes(p,lettering,warm,cold):
    # Keep the tracks clear of the grates and mark both return routes from the lock.
    for side in (-1,1):
        for y,length in ((6.23,4.56),(10.21,1.26),(19,9)):
            box(p,"track",(side*.76,y,.006),(.08,length,.012),STEEL)
            box(p,"rail",(side*.76,y,.016),(.029,length,.009),BRASS)
        for i in range(13):
            y = 4.3+i*1.45
            if abs(y-14)>.65:
                box(p,"tie",(side*.76,y,.025),(.26,.074,.022),COPPER)
        color = RUST if side<0 else TEAL
        light = warm if side<0 else cold
        x = side*4
        for sign in (-1,1):
            for j in range(6):
                box(p,"baffle rib",(x+.263*sign,5.43+j,1.68),(.06,.063,3.23),STEEL)
            for z in (.68,2.69):
                box(p,"conduit",(x+.323*sign,8,z),(.07,5.92,.084),COPPER)
        for y in (5.16,10.84):
            for sign in (-1,1):
                box(p,"corner iron",(x+sign*.251,y,1.72),(.115,.23,3.39),STEEL)
        # The overhead boards face the approach, clear of head height.
        x = side*2.32
        plate(p,"<   BOILER" if side<0 else "RELAY   >",(x,10.8,2.76),2.36,color,lettering)
        plate(p,"LIFT   05",(x,10.87,2.76),2.36,STEEL,lettering,180)
        for dx in (-.94,.94):
            rod(p,(x+dx,10.8,3),(x+dx,10.8,4.43),.022,STEEL)
        for y in (5.22,7.1,10.14,13.4):
            box(p,"path light",(side*3.56,y,.017),(.24,.061,.026),light)
        for y in (16.35, 15.65):
            for i in range(6):
                box(p,"panel seam",(side*(5.1+i*.96),y,1.67),(.062,.09,3.23),STEEL)
        plate(p,"LIFT   05",(side*7.5,16.46,2.38),2.15,RUST,lettering,180)
        for yy in (6,16,20):
            # Feed lines hug the ceiling and terminate in the machines.
            rod(p,(side*2,yy,3.85),(side*11.51,yy,3.85),.114,color)
            for xx in (4.5,7.5,10.5):
                rod(p,(side*xx,yy,3.85),(side*(xx+.14),yy,3.85),.153,BRASS)
    plate(p,"SIGNAL LOCK",(0,16,3.03),2.6,STEEL,lettering)
    plate(p,"LIFT   05",(0,16.07,3.03),2.6,RUST,lettering,180)
    for x in (-1,1):
        rod(p,(x,16,3.24),(x,16,4.49),.024,BRASS)
