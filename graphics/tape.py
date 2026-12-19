"""Physical VHS-C camcorder and post-processing for the found tape."""

from math import sin, exp
from pathlib import Path

from panda3d.core import Filename, Shader, TextNode, Vec3

from entities.player import smooth
from graphics.geometry import box_mesh as box, oval, rod, surface
from graphics.starling import spark
from ui.hud import card
from world.hardware import OFF, RUBBER, STEEL, IVORY
from world.winter import lettering


# Read the existing HDR scene texture so the tape degrades the scene without
# blurring the subtitles or the keyboard prompts.
PLAYBACK = """
#version 120
uniform sampler2D tex;
uniform float exposure;
uniform float tapeTime;
uniform float damage;
uniform float aspect;
varying vec2 v_texcoord;
float hash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx)*.1031);
    p3 += dot(p3,p3.yzx+33.33);
    return fract((p3.x+p3.y)*p3.z);
}
vec3 image(vec2 p) {
    vec3 c = max(vec3(0.), texture2D(tex,p).rgb*exposure-.004);
    return (c*(6.2*c+.5))/(c*(6.2*c+1.7)+.06);
}
void main() {
    vec2 st = v_texcoord;
    float frame = floor(tapeTime*29.97);
    float row = floor(st.y*307.);
    float jitter = hash(vec2(row,frame));
    float drift = fract(tapeTime*.158);
    float band = 1.-smoothstep(.0,.036,abs(st.y-drift));
    float sync = 1.-smoothstep(.108,.145,st.y);
    vec2 uv = st;
    uv.y = (row+.5+.21*sin(frame*1.34))/307.;
    uv.x += .0009*(jitter-.5)+.0007*sin(uv.y*28.+tapeTime*4.);
    uv.x += (.003*band + .031*sync + .072*damage)*(jitter-.5);
    uv.y += .014*damage*sin(frame*.78);
    vec2 dx = vec2(.0021,0.);
    vec3 mid = image(uv);
    vec3 tail = image(uv-2.*dx);
    vec3 c = mid*.49 + image(uv+dx)*.22 + image(uv-dx)*.21 + tail*.08;
    float luma = dot(c,vec3(.299,.587,.114));
    vec3 chroma = vec3(mix(c.r,tail.r,.49),c.g,image(uv+1.3*dx).b);
    c = mix(vec3(luma),chroma,.71)*vec3(.94,1.06,1.04);
    float noise = hash(floor(st*vec2(584.,307.))+frame);
    c = .043+.93*c+(noise-.5)*(.103+.12*band+.37*sync+.76*damage);
    c *= .97+.032*sin(uv.y*964.+frame*3.14);
    c += .24*step(.988-damage*.1,jitter)*step(.73,noise);
    c *= 1.-.37*dot(st-.5,st-.5);
    // Rounded 4:3 viewfinder inside the scope matte.
    vec2 edge = abs(st-.5)*vec2(aspect,1.);
    float mask = 1.-smoothstep(.018,.025,length(max(edge-vec2(.515,.38),vec2(0.))));
    gl_FragColor = vec4(max(c,vec3(0.))*mask,1.);
}
"""


def camcorder(parent):
    body = parent.attach_new_node("found VHS-C")
    casing = surface("graphite",(.073,.085,.104),.38,metallic=.48)
    glass = surface("smoked glass",(.012,.046,.071),.13,metallic=.55)
    box(body,"cassette",(.01,0,.112),(.316,.138,.174),casing)
    box(body,"door",(-.018,-.074,.11),(.231,.012,.127),STEEL)
    box(body,"grip",(.113,.046,.094),(.115,.117,.177),RUBBER)
    for i in range(11):
        box(body,"vent",(.122,-.072,.061+i*.008),(.045,.007,.003),RUBBER)
    for x,w,r,mat in ((-.114,.062,.062,RUBBER),(-.172,.055,.072,STEEL),
                      (-.215,.029,.077,RUBBER),(-.24,.009,.067,glass)):
        rod(body,(x,0,.118),(x-w,0,.118),r,mat,n=24)
    rod(body,(.045,.033,.226),(.184,.033,.226),.027,STEEL,n=14)
    rod(body,(.18,.033,.226),(.236,.033,.226),.04,RUBBER,n=14)
    box(body,"handle",(-.024,.007,.247),(.197,.04,.032),RUBBER)
    for x in (-.105,.052):
        box(body,"bracket",(x,.007,.22),(.021,.038,.065),STEEL)
    for x in (-.068,-.035,-.002):
        box(body,"transport",(x,-.034,.202),(.024,.036,.011),IVORY)
    lettering(body,"VHS-C",(-.02,-.082,.105),.038,(.87,.89,.91,1))
    lettering(body,"12 x   ZOOM",(-.02,-.082,.073),.012,(.87,.68,.47,1))
    oval(body,(-.106,-.082,.15),(.009,.005,.009),OFF)
    led = spark(body)
    led.set_color(1,.075,.012,.94)
    led.set_pos(-.106,-.093,.15)
    led.set_scale(.029)
    return body


class Playback:
    def __init__(self,g):
        self.g = g
        self.clock = 0
        self.quad = g.lighting.pipeline._post_process_quad
        self.original = self.quad.get_shader()
        self.shader = Shader.make(Shader.SL_GLSL,self.original.get_text(Shader.ST_vertex),PLAYBACK)
        self.overlay = g.aspect2d.attach_new_node("tape overlay")
        self.overlay.set_bin("fixed", 32)
        self.overlay.set_depth_test(False)
        self.overlay.set_depth_write(False)
        self.overlay.hide()
        self.font = None
        font = Path("C:/Windows/Fonts/consolab.ttf")
        if font.is_file():
            self.font = g.loader.load_font(Filename.from_os_specific(str(font)).get_fullpath())
        self.active = False
        self.text("REC",-.837,.661)
        self.dot = card(self.overlay,"red light",(-.928,-.874,.665,.719),(1,.046,.027,1))
        self.time = self.text("",.926,.66,True)
        self.date = self.text("",-.931,-.698)
        self.text("SP   VHS-C",.927,-.698,True)
        for x in (-.966,.966):
            for z in (-.748,.748):
                card(self.overlay,"mark",(min(x,x*.92),max(x,x*.92),z-.004,z+.004),(.9,1,.92,.7))
                card(self.overlay,"mark",(x-.004,x+.004,min(z,z*.91),max(z,z*.91)),(.9,1,.92,.7))

    def text(self,value,x,z,right=False):
        label = self.g.menus.text(self.overlay,value,x,z,.065,(.92,.98,.87,1),
                                  align=TextNode.A_right if right else TextNode.A_left)
        if self.font:
            label.node().set_font(self.font)
        label.node().set_shadow(.043,.054)
        label.node().set_shadow_color(.01,.01,.01,.9)
        return label.node()

    def update(self, dt, u, drop, cut):
        g = self.g
        if not self.active:
            self.overlay.show()
            self.quad.set_shader(self.shader)
            self.active = True
            g.round.audio.play("tape_hiss",loop=True,volume=.108)
        self.clock += dt
        t = self.clock
        settle = 1-smooth(drop/.53)
        weight = (.46 if 4.2 <= u < 10.5 else 1)*settle
        # Slow breath, two-foot cadence and a smaller correction at the wrist.
        gait = sin(t*6.3+.38*sin(2.1*t))
        eye = g.camera.get_pos(g.render)
        eye += Vec3(.029*gait,.023*sin(3*t),.019*abs(gait)+.014*sin(t*2.3))*weight
        g.camera.set_pos(g.render,eye)
        h,p,r = g.camera.get_hpr(g.render)
        g.camera.set_hpr(g.render,h+weight*(.58*sin(t*2.2)+.095*sin(t*23)),
                         p+weight*(.43*sin(t*3.6)+.12*sin(t*14.7)),
                         r+weight*(1.56*sin(t*1.7)+.31*gait))
        g.camLens.set_fov(g.camLens.get_hfov()*1.29+.8*weight*sin(1.43*t))
        shock = exp(-6*abs(drop-.54))
        self.quad.set_shader_input("damage",float(min(1,shock+cut+.85*smooth((u-24.86)/.47))))
        self.quad.set_shader_input("tapeTime",float(t))
        self.quad.set_shader_input("aspect",float(g.get_aspect_ratio()))
        self.dot.show() if t%1.15 < .82 else self.dot.hide()
        minutes = 4 if u<4.2 else 12 if u<10.5 else 21 if u<16.2 else 33
        self.time.set_text(f"21:{minutes:02}:{int(t)%60:02}:{int(t*30)%30:02}")
        self.date.set_text("DEC 24  2024")

    def stop(self):
        self.overlay.remove_node()
        if self.active:
            self.quad.set_shader(self.original)
            for name in ("damage","tapeTime","aspect"):
                self.quad.clear_shader_input(name)
        for sound in ("tape_hiss","tape_impact","yob_laugh","tape_transport"):
            self.g.round.audio.stop(sound)
