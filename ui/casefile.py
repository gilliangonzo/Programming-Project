"""The last shot of the film becomes evidence in the file."""
from math import sin, exp
from pathlib import Path
from json import loads, dumps
import numpy as np
from panda3d.core import TextNode, Filename, TextureStage
from entities.player import smooth
from graphics.textures import texture_from_pixels
from ui.hud import card

INK=(.15,.132,.109,1)
RED=(.53,.085,.057,1)
PAPER=(.91,.855,.72,1)
TITLES={"S+":"Christmas Miracle","S":"Silent Night","A":"Survivor",
        "B":"Close Call","C":"Barely Escaped","D":"Against All Odds"}


def paper():
    rng=np.random.default_rng(1984)
    y,x=np.mgrid[-1:1:768j,-1:1:832j]
    v=1-.095*(x**6+y**6)+rng.normal(0,.039,x.shape)
    v-=.075*np.exp(-abs(y-.18)*85)+.036*np.exp(-abs(x+.18)*100)
    ring=np.hypot(x-.77,y+.78)
    v-=.105*np.exp(-abs(ring-.255)*104)
    return texture_from_pixels("buff stock",np.clip(v[:,:,None]*[238,224,191],0,255).astype("uint8"))


class File:
    def __init__(self,m,page):
        self.m=m
        self.sheet=page.attach_new_node("intake sheet")
        self.sheet.set_bin("fixed",46)
        self.photo=page.attach_new_node("instant print")
        self.photo.set_bin("fixed",50)
        self.seal=self.sheet.attach_new_node("rubber stamp")
        self.seal.set_bin("fixed",53)
        self.font=None
        path=Path("C:/Windows/Fonts/consola.ttf")
        if path.exists():
            self.font=m.game.loader.load_font(Filename.from_os_specific(str(path)).get_fullpath())
        def label(parent,text,x,z,size,color=INK,align=TextNode.A_left,serif=False):
            n=m.text(parent,text,x,z,size,color,2 if serif else 0,align)
            if self.font and not serif:
                n.node().set_font(self.font)
            return n
        s=self.sheet
        card(s,"shadow",(-.9,.96,-.84,.78),(0,0,0,.67)).set_bin("fixed",43)
        card(s,"folder",(-.95,.94,-.79,.86),(.52,.345,.17,1)).set_bin("fixed",44)
        card(s,"form",(-.91,.91,-.75,.81),(1,1,1,1)).set_texture(paper())
        s.get_child(s.get_num_children()-1).set_bin("fixed",45)
        self.header=label(s,"",-.77,.668,.039,RED)
        m.title=label(s,"",-.77,.49,.109,INK,serif=True)
        for z in (.607,.422,-.29):
            card(s,"rule",(-.77,.76,z,z+.004),INK)
        m.stats=[]
        self.rows=[]
        for i,name in enumerate(("Elapsed","Subject","Tasks completed","Hits taken","Glass thrown",
                                 "Traps sprung","Doors slammed","Santa stunned")):
            row=s.attach_new_node(name)
            self.rows.append(row)
            z=.333-i*.078
            label(row,name,-.75,z,.04)
            m.stats.append(label(row,"",.74,z,.042,INK,TextNode.A_right))
        m.report=label(s,"",-.75,-.376,.038,RED)
        m.incident=label(s,"",-.75,-.466,.042)
        m.incident.node().set_wordwrap(34)
        self.best=label(s,"",-.75,-.68,.036)
        self.image=card(self.photo,"evidence",(-.54,.54,-.21,.30),(1,1,1,1))
        self.image.set_bin("fixed",51)
        card(self.photo,"print",(-.59,.59,-.374,.35),PAPER)
        self.caption=label(self.photo,"",-.505,-.304,.041)
        self.caption.set_bin("fixed",52)
        card(self.photo,"tape",(-.18,.18,.282,.405),(.7,.58,.38,.78)).set_bin("fixed",52)
        slip=card(self.seal,"disposition",(-.443,.443,-.22,.22),(.95,.95,.93,1))
        slip.set_texture(paper())
        slip.set_bin("fixed",52)
        for w,h in ((.377,.18),(.354,.158)):
            for k in (-1,1):
                card(self.seal,"edge",(-w,w,k*h-.005,k*h+.005),RED)
                card(self.seal,"edge",(k*w-.005,k*w+.005,-h,h),RED)
        m.grade=label(self.seal,"",0,-.034,.17,RED,TextNode.A_center,True)
        m.grade_label=label(self.seal,"",0,-.119,.045,RED,TextNode.A_center)
        m.gift_bonus=label(page,"",.99,-.573,.042,PAPER,TextNode.A_center)
        self.actions=page.attach_new_node("actions")
        self.actions.set_bin("fixed",56)
        m.button(self.actions,"Retry level",.54,-.735,m.game.replay,.064)
        m.button(self.actions,"Main menu",1.08,-.735,m.game.main_menu,.064)
        self.still=None
        self.time=0

    def begin(self,r,won):
        m=self.m
        g=m.game
        self.time=0
        self.outcome=m.incident.node().get_text()
        self.header.node().set_text("COUNTY SEARCH UNIT    /    25 DEC    /    "+("CLOSED" if won else "OPEN"))
        m.title.node().set_text("Christmas Morning" if won else "Missing person")
        self.caption.node().set_text("06:42   ALL FIVE ACCOUNTED FOR" if won else "LAST SEEN   /   "+("ESTATE","GROUNDS","CELLAR")[g.level-1])
        self.image.set_texture(self.still or g.win.get_screenshot(),1)
        self.image.set_tex_scale(TextureStage.get_default(),1,.765 if won else 1)
        self.image.set_tex_offset(TextureStage.get_default(),0,.118 if won else 0)
        self.still=None
        m.grade_label.node().set_text(TITLES[r.grade()] if won else "LAST CONTACT")
        m.grade.node().set_text(r.grade() if won else "MISSING")
        m.grade.set_scale(.17 if won else .084)
        self.best.node().set_text(("Try breaking glass away from your route." if g.level!=2 else "Hide in snow before he sees you."))
        if won:
            path=g.settings_path.with_name("records.json")
            try:
                record=loads(path.read_text())
                best=int(record["seconds"])
            except (OSError,ValueError,TypeError,KeyError,OverflowError):
                best=0
            self.best.node().set_text(f"Previous best   {best//60:02}:{best%60:02}" if best else "First recorded escape")
            elapsed=int(r.run_stats()['elapsed'])
            if best<=0 or elapsed<best:
                try:
                    path.write_text(dumps({"seconds":elapsed}))
                except OSError:
                    pass
        self.animate(0 if won else 7)

    def animate(self,t):
        m=self.m
        old,self.time=self.time,t
        if t-old<1:
            for beat,name,vol in ((.16,"cloth",.58),(1.31,"paper_release",.5),(4.69,"vault_thud",.88),
                                  (4.74,"shut",.55),(5.19,"distant_sleigh",.42)):
                if old<beat<=t:
                    m.game.round.audio.play(name,volume=vol)
            if 2<t<4.32 and int(t*10)!=int(old*10):
                m.game.round.audio.play("task_tick",volume=.09,pitch=.74)
        u=smooth((t-.08)/1.13)
        v=smooth((t-1.05)/.76)
        a=max(0,t-4.69)
        kick=sin(a*63)*exp(-a*13)
        self.sheet.set_pos_hpr(-.465,0,-.014-2.1*(1-u)+.041*kick,0,0,-1.6-9*(1-u))
        self.photo.set_pos_hpr(.94+1.95*(1-v),0,.405+.34*(1-v),0,0,6+15*(1-v))
        for i,row in enumerate(self.rows):
            row.show() if t>1.62+.136*i else row.hide()
        m.incident.node().set_text(self.outcome[:int(len(self.outcome)*smooth((t-2)/2.28))])
        self.seal.set_pos_hpr(1.42,0,-.215,0,0,-9+2*kick)
        self.seal.set_scale(1+1.85*(1-smooth((t-4.49)/.2))-.12*kick)
        self.seal.show() if t>=4.49 else self.seal.hide()
        m.gift_bonus.show() if t>=5 else m.gift_bonus.hide()
        self.actions.show() if t>=7 else self.actions.hide()
