"""Static finish layers built before the room batches are closed."""
from math import sin
from panda3d.core import ColorBlendAttrib
from graphics.atmosphere import soft_card
from graphics.geometry import box_mesh as box, oval, rod, surface
from world.dressing import coal, cream, gold, red, fire

GLASS = surface("frozen panes", (.09,.16,.23), .31, emission=(.04,.08,.16))
STONE = surface("slate", (.09,.12,.14), .78)


def trim(floor, x, y, vertical, door):
    wall = floor.visuals.attach_new_node("panelling")
    wall.set_pos(x, y, 0)
    wall.set_h(90 if vertical else 0)
    wood = floor.surfaces["wood"]
    for offset, length in ((-1.42, 1.16), (1.42, 1.16)) if door else ((0, 4),):
        for z, depth, height, mat in ((.12,.45,.23,wood),(.26,.48,.045,gold),
                                      (.99,.47,.085,wood),(1.05,.48,.025,gold)):
            box(wall, "moulding", (offset,0,z), (length,depth,height), mat)
        for side in (-1,1):
            box(wall, "pilaster", (offset+side*length*.37,0,.62), (.055,.414,.72), wood)


def finish_rooms(floor):
    wood = floor.surfaces["wood"]
    for (ix, iy), room in floor.tiles.items():
        x, y = ix*4+2, iy*4+2
        p = floor.visuals
        box(p, "rafter", (x,y,3.37), (4,.18,.23), wood)
        if room == "glass":
            box(p, "skylight", (x,y,3.46), (3.94,3.94,.045), GLASS)
            for i in (-1,0,1):
                box(p, "mullion", (x+i,y,3.39), (.07,4,.13), coal)
            # Leave the imported floor exposed. Border the glasshouse along solid walls.
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                if (ix+dx,iy+dy) not in floor.tiles:
                    box(p,"brass edging",(x+1.68*dx,y+1.68*dy,.003),
                        (.038 if dx else 4, .038 if dy else 4, .006),gold)
        if room in ("dining","trophy","east") and ix % 2 == 1:
            box(p,"threadbare runner",(x,y,.012),(1.57,3.96,.012),red)
            for i in range(15):
                box(p,"tassel",(x-.7+.1*i,y-1.94,.021),(.036,.1+.08*sin(i),.008),cream)
    for zone in floor.spec["hide_zones"]:
        for i in range(9):
            oval(floor.visuals,(zone["x"]+.13*sin(i),zone["y"]-.63-.14*i,.023),
                 (.08,.14,.006),STONE if i%3 else coal,7)
    for item in floor.spec["props"]:
        kind = item["id"]
        if kind not in ("rack","case","hutch","pot","crate"):
            continue
        p = floor.visuals.attach_new_node(kind)
        p.set_pos(item["x"],item["y"],0)
        if kind in ('case','hutch') and item['y'] < 13:
            p.set_h(180)
        w,d,h = (item[k] for k in ("width","depth","height"))
        if d>w:
            p.set_h(90)
            w,d=d,w
        if kind == "rack":
            rod(p,(0,0,0),(0,0,2),.056,wood)
            for side in (-1,1):
                rod(p,(0,0,1.48),(.29*side,0,1.84),.04,gold)
                oval(p,(side*.16,0,1.01),(.13,.16,.62),coal)
        elif kind == "pot":
            rod(p,(0,0,0),(0,0,.51),.18,wood,.31)
            rod(p,(0,0,.46),(0,0,.51),.318,gold)
            rod(p,(0,0,.5),(0,0,2),.05,wood,.016)
            for i in range(10):
                rod(p,(0,0,.62+.12*i),((-.39 if i%2 else .39)*(1-i/14),.17*sin(i),.83+.11*i),.027,wood,.007)
        else:
            box(p,kind,(0,0,h/2),(w,d,h),wood)
            for side in (-1,1):
                box(p,"inlay",(w*.23*side,-d/2,h*.54),(w*.4,.035,h*.76),coal)
                oval(p,(side*.23*w,-d/2-.04,h*.55),(.044,.04,.045),gold)
                if kind=="case":
                    oval(p,(side*.23*w,-d/2-.05,1.16),(.15,.019,.2),cream)
                    oval(p,(side*.23*w,-d/2-.08,1.17),(.13,.009,.044),coal)
            if kind=="hutch":
                for i in range(3):
                    z=h+.18+.08*sin(i*2)
                    rod(p,(.53+i*.1,0,h),(.53+i*.1,0,z),.038,cream)
                    oval(p,(.53+i*.1,0,z+.04),(.022,.022,.065),fire)
                    halo=soft_card(p,"candle halo",(1,.48,.15,.28),unlit=True)
                    halo.set_pos(.53+i*.1,-.07,z+.04)
                    halo.wrt_reparent_to(floor.decor.live)
                    floor.decor.halos.append(halo)
                    halo.set_scale(.23)
                    halo.set_billboard_point_eye()
                    halo.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                        ColorBlendAttrib.O_incoming_alpha,ColorBlendAttrib.O_one))
