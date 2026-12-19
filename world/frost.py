"""Exterior-only meshes and light fixtures."""
from math import cos, sin, exp, pi
from random import Random
from panda3d.core import (Geom,GeomVertexData,GeomVertexWriter,GeomTriangles,Vec3,
                          ColorBlendAttrib,BitMask32)
from graphics.geometry import FORMAT, finish, rod, box_mesh as box, turn, surface
from graphics.atmosphere import contact_shadow, soft_card
from graphics.frost import finish as material

snow, stone, wood, iron, zinc, bark, fir = map(material,
    ("snow","slate","timber","iron","zinc","bark","fir"))
amber = surface("lamp",(1,.47,.14),.4,emission=(6,1.85,.29))


def grid(parent,name,rows,mat,scale=1):
    data = GeomVertexData(name,FORMAT,Geom.UH_static)
    pos,norm,tan,uv = [GeomVertexWriter(data,k) for k in ("vertex","normal","tangent","texcoord")]
    faces = GeomTriangles(Geom.UH_static)
    w = len(rows[0])
    data.set_num_rows(w * len(rows))
    for j,row in enumerate(rows):
        for i,p in enumerate(row):
            u = (row[min(w-1,i+1)]-row[max(0,i-1)]).normalized()
            v = rows[min(j+1,len(rows)-1)][i]-rows[max(0,j-1)][i]
            normal = u.cross(v).normalized()
            pos.add_data3(p)
            norm.add_data3(normal)
            tan.add_data4(*u,1)
            uv.add_data2(i*scale,j*scale)
            k = j*w+i
            if i and j:
                faces.add_vertices(k-w-1,k-w,k)
                faces.add_vertices(k-w-1,k,k-1)
    return finish(parent,name,(0,0,0),mat,data,faces)


def terrain(p, pockets):
    # Continuous heightfield, independent of the collision and route grids.
    def rim_height(u,v):
        d = (u*u+v*v)**.5
        ridge = 1.17 + .074*sin(4*u+3*v)
        lip = .42 + .14*sin(3*u+v) + .085*cos(6*v)
        return .018 + 1.46*exp(-(.88*d)**3) + lip*.52*exp(-((d-ridge)/.363)**2)

    def point(x,y):
        edge = min(abs(y-2)-1.17, max(abs(x+14)-1.16,abs(y-2)-14),
                   max(abs(x+32)-1.14,abs(y-5)-3))
        wave = .54*sin(1.7*x+.91*y)+.31*cos(2.5*y-x)+.15*sin(5*x+y)
        a = min(1,max(0,edge+.53*wave+.35+.17*sin(x*3+y*2)))
        bank = max(0,abs(y-2)-17,-x-33 if abs(y-2)>3 else 0)
        z = -.075 + a*(.155+.128*wave+.055*sin(.54*x+.8*y)+bank*.15)
        d = ((x+14)**2+(y-2)**2)**.5
        z += (.37+.14*wave)*exp(-((d-2.54)**2)*2)
        for cx,cy in pockets:
            if abs(x-cx)>2 or abs(y-cy)>2:
                continue
            u,v = x-cx,(y-cy)*1.18
            blend = min(1,max(0,(1.85-(u*u+v*v)**.5)*3))
            z += (rim_height(u,v)-z)*blend
        return Vec3(x,y,z)
    rows = [[point(i*.25-36,j*.25-20) for i in range(177)] for j in range(177)]
    grid(p,"scoured snow",rows,snow,.103)
    # Sample the actual tessellated ground at the center of each hiding zone.
    heights = {(x,y): rows[int((y+20)*4)][int((x+36)*4)].z for x,y in pockets}
    rng = Random(34)
    for cx,cy in pockets:
        shade = contact_shadow(p,1.23,1.02)
        shade.set_pos(cx,cy,.036)
        shade.set_color(.055,.16,.31,.57)
        for k in range(3):
            angle = k*2.1 + rng.uniform(-.45,.45)
            x,y = cx+1.17*cos(angle),cy+.99*sin(angle)
            foot = point(x,y)-Vec3(0,0,.16)
            tip = foot+Vec3(.19*cos(angle),.19*sin(angle),rng.uniform(.49,.72))
            rod(p,foot,tip,.032,bark,.009,6)
            for j in range(5):
                start = foot+(tip-foot)*(.44+.093*j)
                end = start+Vec3(.16*(-1)**j,.12*sin(j+angle),.145)
                rod(p,start,end,.036,fir,.006,6)
                rod(p,start+Vec3(0,0,.027),end,.016,snow,.005,5)
    rng = Random(34)
    for x,y,count,angle in [(-36,2,41,0),(-14,-13,30,90),(-32,3,5,90)]:
        path = p.attach_new_node("causeway")
        path.set_pos(x,y,0)
        path.set_h(angle)
        for j in range(5):
            for i in range(count):
                t = i+.5*(j%2)
                if not angle and abs(x+t+14)<1.48:
                    continue
                slab = box(path,"paver",(t+.5,(j-2)*.51,-.051+rng.uniform(-.007,.007)),
                           (.977,.489,.112),stone)
                slab.set_h(rng.uniform(-1,1))
                slab.set_color_scale(*([rng.uniform(.64,1.22)]*3),1)
    box(p,"lane",(-39,2,-.06),(6,4,.1),snow)
    return heights


def shadow(p,x,y,r):
    contact_shadow(p,r,r*.78).set_pos(x,y,.172)


def pine(p,h,rng):
    p.set_h(rng.uniform(0,360))
    shadow(p,0,0,h*.44)
    lean = rng.uniform(-.085,.085)
    rod(p,(0,0,0),(h*lean,0,h*.98),h*.038,bark,.021,10)
    perimeter = p.get_x() < -36 or abs(p.get_y()-2) > 18
    # Build the reduced silhouette directly for the distant tree line.
    layers = 20 if p.get_x() < -36 else 30 if perimeter else 41
    samples = (0,1,4,7,10,12) if perimeter else range(13)
    for i in range(layers):
        a = i*2.4+rng.random()*.41
        t = i/(layers+1)
        length = h*(.29-.24*t)*rng.uniform(.73,1.14)
        z = h*(.3+.69*t)
        rows = []
        for j in samples:
            f = j/12
            row = []
            for k in range(-2,3):
                w = length*k*(1-.89*f)*rng.uniform(.104,.15)*(.56 if j%2 and abs(k)==2 else 1.35)
                d = length*(f+(.07 if k==0 else rng.uniform(-.04,.08)+.068*abs(k)))
                dz = length*(.08-.41*f+.18*f**5-.22*abs(k)*(.81-f*.64)+rng.uniform(-.046,.046))
                row.append(Vec3(lean*z+d*cos(a)-w*sin(a),d*sin(a)+w*cos(a),z+dz))
            rows.append(row[::-1])
        spray = grid(p,"spray",rows,fir,.165)
        spray.set_two_sided(True)
        if p.get_x() < -36:
            spray.hide(BitMask32.bit(2))
        if rng.random()<.72:
            cap = [[v+Vec3(0,0,.026) for v in row[1:4]] for row in rows[:rng.randint(7,13)]]
            # The branch already casts this silhouette.
            grid(p,"rime",cap,snow,.16).hide(BitMask32.bit(2))


def lamp(yard,p,x,y,z):
    turn(p,(x,y,z),[(0,.12),(.26,.105)],amber,12)
    turn(p,(x,y,z),[(-.04,.08),(0,.14),(.018,.14)],iron,12)
    turn(p,(x,y,z),[(.25,.21),(.365,.072),(.4,0)],iron,16)
    for dx in (-.082,.082):
        rod(p,(x+dx,y-.08,z),(x+dx,y-.08,z+.27),.012,iron)
    halo = soft_card(yard.root,"lamp haze",(1,.43,.098,.46),unlit=True)
    halo.set_pos(p.get_pos(yard.root)+p.get_quat(yard.root).xform(Vec3(x,y,z+.12)))
    halo.set_billboard_point_eye()
    halo.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                    ColorBlendAttrib.O_incoming_alpha,ColorBlendAttrib.O_one))
    yard.halos.append(halo)
    pool = soft_card(p,"lantern spill",(1,.39,.09,.28),unlit=True)
    pool.set_pos(x,y-.58,.125)
    pool.set_p(-90)
    pool.set_scale(2.4,1,2.6)
    pool.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                    ColorBlendAttrib.O_incoming_alpha,ColorBlendAttrib.O_one))


def signpost(yard,p,x,y,lettering):
    sign = p.attach_new_node("wayfinder")
    sign.set_pos_hpr(x,y+2.1,0,78,0,0)
    shadow(p,x,y+2.1,1.2)
    for side in (-1,1):
        box(sign,"post",(.48*side,0,1.14),(.144,.16,2.48),wood)
        rod(sign,(.48*side,.08,.24),(-.48*side,.08,1.44),.05,wood)
    for i,(name,side) in enumerate([("GENERATOR",1),("TOOL SHED",-1),("IRON GATE",1)]):
        plank = sign.attach_new_node("arrow")
        plank.set_pos_hpr(.12*side,-.13,1.08+.422*i,0,0,side*(5-i*4))
        box(plank,"oak",(0,0,0),(1.89,.106,.34),wood)
        box(plank,"snow",(0,0,.183),(1.88,.12,.044),snow)
        box(plank,"tip",(.945*side,0,0),(.24,.095,.24),wood).set_r(45)
        lettering(plank,name,(0,-.061,-.064),.184,(1,.84,.61,1))
        for s in (-1,1):
            rod(plank,(s*.71,0,0),(s*.71,-.07,0),.023,iron)
    box(sign,"beam",(0,0,2.32),(1.44,.22,.13),wood)
    box(sign,"bracket",(0,-.11,2.36),(.33,.39,.105),iron)
    lamp(yard,sign,0,-.13,2.43)


def cabin(yard,x,y,side):
    p = yard.static.attach_new_node("gable")
    p.set_pos_hpr(x,y,0,180 if side<0 else 0,0,0)
    rng = Random(int(y+30))
    for xx,yy,heading in ((-1.59,-1.96,0),(1.59,-1.96,0),(-2.37,.52,-90),(2.37,.52,90)):
        haze = soft_card(p,"frost bloom",(1,.48,.12,.24),unlit=True)
        haze.set_pos_hpr(xx,yy,1.57,heading,0,0)
        haze.set_scale(1.16,1,1.24)
        haze.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                         ColorBlendAttrib.O_incoming_alpha,ColorBlendAttrib.O_one))
    for s in (-1,1):
        for j in range(5):
            strip = box(p,"weathering",(s*2.236,.8,.35+j*.069),(.019,5.1,.07),wood)
            strip.set_color_scale(*([.38+j*.115]*3),1)
        box(p,"post",(s*2.16,-1.76,1.5),(.24,.27,3.14),wood)
        box(p,"frame",(s*1.05,-1.76,1.38),(.18,.23,2.76),iron)
        box(p,"siding",(s*1.59,-1.74,1.44),(1.06,.135,2.88),wood)
        box(p,"sill",(s*1.58,-1.82,.28),(1.21,.12,.56),iron)
        box(p,"flashing",(s*2.245,.8,.21),(.092,5.12,.42),iron)
        for z in (.65,2.42):
            box(p,"rail",(s*2.25,.8,z),(.096,5.12,.097),wood)
        for j in range(3):
            for k in range(2):
                box(p,"pane",(s*2.24,.09+j*.44,1.31+k*.49),(.055,.4,.44),amber)
        for j in range(2):
            box(p,"frosted",(s*1.59,-1.819,1.41+j*.44),(.72,.045,.38),amber)
        for z in (1.04,2.08):
            box(p,"window trim",(s*2.29,.53,z),(.15,1.64,.11),wood)
            box(p,"window trim",(s*1.59,-1.87,z),(.9,.14,.09),wood)
        for j in range(4):
            box(p,"mullion",(s*2.28,-.13+.44*j,1.56),(.09,.048,1.08),iron)
        box(p,"mullion",(s*1.59,-1.86,1.61),(.049,.038,1.06),iron)
        box(p,"brace",(s*2.29,.56,1.4),(.07,1.53,.105),wood).set_p(16*s)
        box(p,"brace",(s*1.59,-1.89,1.5),(.87,.064,.11),wood).set_r(14*s)
        for j in range(8):
            rod(p,(s*2.67,-2+j*.67,2.92),(s*2.67,-2+j*.67,rng.uniform(2.46,2.84)),.042,snow,.004)
        roof = p.attach_new_node("roof")
        roof.set_pos_hpr(s*1.35,.78,3.54,0,0,s*24)
        box(roof,"tin",(0,0,0),(3,6,.18),zinc)
        box(roof,"mantle",(0,0,.16),(3,6,.18),snow)
        for j in range(15):
            box(roof,"cornice",(-1.4+j*.2,-3,.17),(.23,rng.uniform(.08,.31),rng.uniform(.15,.31)),snow)
        rod(p,(s*2.68,-2.21,2.9),(s*2.68,3.7,2.9),.084,iron)
        rod(p,(s*2.68,-1.64,2.9),(s*2.68,-1.64,.22),.078,iron)
    for j in range(12):
        box(p,"gable",(0,-1.78,2.72+j*.121),(5.16-j*.44,.16,.13),wood)
    box(p,"wall bracket",(0,-1.99,2.83),(.12,.54,.086),iron)
    lamp(yard,p,0,-2.13,2.43)
    box(p,"junction",(-1.59,-1.94,.82),(.42,.25,.56),zinc)
    rod(p,(-1.59,-1.98,.6),(-1.59,-1.98,0),.038,iron)
    rod(p,(1.67,2.16,2.85),(1.67,2.16,4.65),.155,iron)
    turn(p,(1.67,2.16,4.62),[(0,.245),(.19,.04)],zinc)
    shadow(p,0,-1.7,3)
