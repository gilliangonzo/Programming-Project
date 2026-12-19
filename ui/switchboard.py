"""Brass sockets and insulated cable. Node count stays fixed while drawing."""
from itertools import pairwise
from math import ceil, sin

import numpy as np
from direct.showbase.DirectObject import DirectObject
from panda3d.core import TextNode

from graphics.textures import texture_from_pixels
from ui.hud import card
from ui.menus import BONE, GOLD, GRAY

COLORS = ((1,.34,.25,1), (.23,.85,1,1), (1,.79,.23,1))
MINT = (.43,1,.73,1)
INK = (.035,.055,.073,1)
WHITE = (1,1,1,1)


def dial_texture():
    y,x = np.mgrid[-1:1:128j,-1:1:128j]
    r = np.hypot(x,y)
    rim = np.interp(r, [0,.45,.62,.64,.69,.73,.78,.81,.91,.95,1],
                    [.94,.78,.84,1,.28,.15,.24,1,.65,.22,.09])
    rim += np.exp(-((x+.26)**2+(y+.4)**2)*18)*.52
    rim -= .14*y
    rgba = np.empty((*x.shape,4),np.uint8)
    rgba[:,:,:3] = np.clip(rim[:,:,None]*255,0,255)
    rgba[:,:,3] = np.clip((1-r)*64,0,1)*255
    return texture_from_pixels("machined terminal",rgba)


def enamel():
    y,x = np.mgrid[-1:1:480j,-1:1:672j]
    d = np.maximum(abs(x)*1.4-.4,abs(y))
    light = np.interp(d,[0,.95,.96,.97,.98,.99,1],[1,.79,1.35,.8,1.7,.42,.19])
    light += .22*np.cos(x*4-y*3) - .25*y
    grain = np.random.default_rng(48).normal(0,2,x.shape)
    pixels = light[:,:,None]*(26,39,45)+grain[:,:,None]
    return texture_from_pixels("enameled steel",pixels.clip(0,255).astype("uint8"))


class Switchboard(DirectObject):
    LEFT, TOP, SPAN = -.985, .525, 1.16

    def __init__(self, g, dial, steel):
        self.g = g
        self.root = root = g.hud.live.attach_new_node("relay panel")
        root.set_depth_write(False)
        root.set_depth_test(False)
        root.set_bin("fixed", 20)
        root.hide()
        self.last = self.mouse = None
        self.drag = False
        self.board = None
        self.dial = dial
        self.tiles, self.wire, self.ends, self.links = [], [], [], []
        card(root,"casing",(-1.09,1.09,-.795,.795),WHITE).set_texture(steel)
        card(root,"recess",(-1.008,.198,-.658,.548),(.016,.029,.038,1))
        card(root,"brass",(-.986,.99,.568,.574),GOLD)
        for x in (-1.021,1.021):
            for z in (-.722,.722):
                self.disk(x,z,.025,GRAY,21)
                slot = card(root,"slot",(-.013,.013,-.002,.002),INK)
                slot.set_pos_hpr(x,0,z,0,0,32)
                slot.set_bin("fixed",22)
        self.heading = self.text("",-.955,.634,.075,BONE,1)
        self.progress = self.text("",.97,.65,.041,GOLD,right=True)
        self.text("THREE CIRCUITS",.275,.444,.046,GOLD)
        self.text("Join matching numbers.\nEmpty tiles are fine.\nCrossed wires make noise.",.275,.353,.048,BONE)
        self.status = []
        for i,color in enumerate(COLORS):
            z = .094-i*.11
            self.disk(.321,z,.044,color,22)
            self.text(str(i+1),.321,z-.017,.052,INK,center=True)
            self.status.append(self.text("",.402,z-.016,.043,color))
        self.text("Drag between sockets\nor use 1–3 and arrows.",.275,-.256,.043,BONE)
        self.text("Backspace   Undo / clear\nEsc   Leave and save",.275,-.402,.04,GRAY)
        self.focus = self.text("",.275,-.595,.042,MINT)
        self.info = self.text("",0,-.727,.041,GOLD,center=True)
        self.damage = [self.text("×",0,0,.113,(.49,.31,.24,1),center=True) for _ in range(5)]
        for _ in range(36):
            tile = card(root,"contact",(-.478,.478,-.478,.478),WHITE)
            tile.set_bin("fixed",21)
            stud = self.disk(0,0,.017,(.2,.29,.31,1),22)
            self.tiles.append((tile,stud))
            cable = root.attach_new_node("cable")
            for width, z, layer in ((.075,0,23),(.047,.009,24)):
                part = card(cable,"insulation",(-.5,.5,z-width/2,z+width/2),WHITE)
                part.set_bin("fixed",layer)
            cable.get_child(0).set_color_scale(.51,.51,.51,1)
            self.wire.append(cable)
            self.links.append(self.disk(0,0,.037,WHITE,25))
        for i in range(6):
            cap = self.disk(0,0,.077,COLORS[i//2],27)
            label = self.text(str(i//2+1),0,0,.073,INK,center=True)
            self.ends.append((cap,label))
        self.selector = root.attach_new_node("cursor")
        for s in (-1,1):
            for frame in ((-.49,.49,s*.475-.014,s*.475+.014),
                          (s*.475-.014,s*.475+.014,-.49,.49)):
                edge = card(self.selector,"focus",frame,WHITE)
                edge.set_bin("fixed",29)
        for key in ("arrow_up","arrow_down","arrow_left","arrow_right","backspace"):
            self.accept(key,self.key,[key])
        self.accept("mouse1", self.press)
        self.accept("mouse1-up", self.release)

    def text(self,value,x,z,size,color,font=0,*,right=False,center=False):
        align = TextNode.A_center if center else TextNode.A_right if right else TextNode.A_left
        path = self.g.menus.text(self.root,value,x,z,size,color,font,align)
        path.set_bin("fixed",28)
        return path

    def disk(self,x,z,size,color,layer):
        node = card(self.root,"socket",(-size,size,-size,size),color)
        node.set_texture(self.dial)
        node.set_pos(x,0,z)
        node.set_bin("fixed",layer)
        return node

    def key(self,key):
        if self.g.state == "PLAYING" and self.g.round.tasks.active == "T2":
            if isinstance(key, str):
                self.mouse = None
            self.g.task_keys.append(key)

    def point(self):
        g = self.g
        if not g.interactive or not g.mouseWatcherNode.has_mouse():
            return None
        x,y = g.mouseWatcherNode.get_mouse()
        scale = self.root.get_sx()
        col = (x*g.get_aspect_ratio()/scale-self.LEFT)/self.step
        row = (self.TOP-y/scale)/self.step
        return (int(col),int(row)) if min(col,row)>=0 and max(col,row)<self.board.size else None

    def press(self):
        if self.board and self.g.state == "PLAYING" and self.g.round.tasks.active == "T2":
            self.mouse = self.point()
            if self.mouse is not None:
                self.drag = True
                self.key(("start",self.mouse))

    def motion(self):
        if self.board is None:
            return
        point = self.point()
        if point is not None and point != self.mouse:
            if self.drag:
                self.key(("draw",point))
            self.mouse = point

    def release(self):
        if self.drag:
            self.motion()
            self.drag = False

    def xy(self,cell):
        x,y = cell
        return self.LEFT+(x+.5)*self.step, self.TOP-(y+.5)*self.step

    def update(self, tasks):
        if tasks.active != "T2":
            if self.board:
                self.g.hud.objectives.root.show()
            self.root.hide()
            self.drag = False
            self.board = None
            return
        self.root.show()
        self.root.set_scale(min(1,self.g.get_aspect_ratio()/1.15))
        b = tasks.circuit
        if self.board is not b:
            self.g.hud.objectives.root.hide()
            self.board = b
            self.last = self.mouse = None
            self.step = self.SPAN/b.size
            self.heading.node().set_text("Lift relay" if tasks.basement else "Generator relay" if tasks.outdoors else "Kitchen breaker")
            damaged = 0
            for mark in self.damage:
                mark.hide()
            for i,(tile,stud) in enumerate(self.tiles):
                if i>=b.size**2:
                    tile.hide()
                    stud.hide()
                    continue
                cell = i%b.size, i//b.size
                x,z = self.xy(cell)
                tile.show()
                tile.set_pos(x,0,z)
                tile.set_scale(self.step)
                tile.set_color(*((.105,.168,.182,1) if cell in b.cells else (.026,.027,.032,1)))
                stud.set_pos(x,0,z)
                stud.show() if cell in b.cells else stud.hide()
                if cell not in b.cells:
                    mark = self.damage[damaged]
                    mark.set_pos(x,0,z-.037)
                    mark.show()
                    damaged += 1
            for (cap,label),cell in zip(self.ends,b.terminals):
                x,z = self.xy(cell)
                cap.set_pos(x,0,z)
                label.set_pos(x,0,z-.024)
        x,z = self.xy(b.cursor)
        self.selector.set_pos(x,0,z)
        self.selector.set_scale(self.step)
        self.selector.set_color_scale(*(COLORS[b.drawing] if b.drawing is not None else WHITE))
        pulse = 1.08 + .09*sin(self.g.round.elapsed*8)
        for j,(cap,_) in enumerate(self.ends):
            cap.set_scale(pulse if b.drawing == j//2 else 1)
        alarm = any(e.state == "CHASE" for e in self.g.round.active)
        state = (tuple(map(tuple,b.paths)),b.drawing,ceil(b.focus),alarm,b.error if b.fault else "")
        if self.last == state:
            return
        self.last = state
        self.progress.node().set_text(f"{sum(tasks.switches)} / 3   CONNECTED")
        self.focus.node().set_text(f"ENEMIES SLOWED    {ceil(b.focus)} s" if b.focus else "NORMAL SPEED")
        msg = "Start at a numbered socket" if b.drawing is None else "Trace a path  /  Backtrack to undo"
        self.info.node().set_text("CHASE   /   ESC TO RUN" if alarm else b.error if b.fault else msg)
        self.info.node().set_text_color(*(COLORS[0] if alarm or b.fault else GOLD))
        seg = tip = 0
        for i,path in enumerate(b.paths):
            self.status[i].node().set_text("LOCKED" if i in b.locked else "CONNECTED" if b.connected(i)
                                           else "ROUTING" if path else "OPEN")
            for a,c in pairwise(path):
                x,z = self.xy(a)
                xx,zz = self.xy(c)
                cable = self.wire[seg]
                cable.show()
                cable.set_pos_hpr((x+xx)/2,0,(z+zz)/2,0,0,90 if x==xx else 0)
                cable.set_sx(self.step)
                cable.set_color_scale(*COLORS[i])
                seg += 1
            for cell in path:
                if cell not in b.terminals:
                    joint = self.links[tip]
                    x,z = self.xy(cell)
                    joint.show()
                    joint.set_pos(x,0,z)
                    joint.set_color(*COLORS[i])
                    tip += 1
        for node in self.wire[seg:] + self.links[tip:]:
            node.hide()
