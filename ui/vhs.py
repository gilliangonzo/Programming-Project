"""Playback treatment for the title screen only."""
from panda3d.core import Shader, TextNode
from ui.hud import card

# The same HDR source as the memory tapes, with the full widescreen composition.
SCENE = """
#version 120
uniform sampler2D tex;
uniform float exposure;
uniform vec2 transport;
varying vec2 v_texcoord;
float rand(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711,.00584))));}
vec3 film(vec2 uv){
    vec3 x=max(vec3(0.),texture2D(tex,clamp(uv,.002,.998)).rgb*exposure-.004);
    return x*(6.2*x+.5)/(x*(6.2*x+1.7)+.06);
}
void main(){
    vec2 p=v_texcoord;
    float t=transport.x, hit=transport.y;
    float row=floor(p.y*360.);
    float n=rand(vec2(row,floor(30.*t)))-.5;
    float bottom=1.-smoothstep(.018,.046,p.y);
    float band=1.-smoothstep(0.,.045,abs(p.y-fract(t*.113+.31)));
    vec2 uv=p;
    uv.y=(row+.5)/360.;
    uv.x+=.00085*sin(p.y*24.+t*2.)+n*(.0016+.009*band+.05*bottom+.013*hit);
    vec2 d=vec2(.0026+.005*hit,0.);
    vec3 mid=film(uv), left=film(uv-d), right=film(uv+d);
    vec3 c=mid*.56+.22*(left+right);
    c.rb=mix(c.rb,vec2(left.r,right.b),.56);
    c=mix(vec3(dot(c,vec3(.299,.587,.114))),c,.79)*vec3(.95,1.04,1.10);
    c+=vec3(.018,.027,.044)+.04*band+.1*bottom;
    gl_FragColor=vec4(c,1.);
}
"""
VERT = """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
varying vec2 uv;
void main(){gl_Position=p3d_ModelViewProjectionMatrix*p3d_Vertex;uv=p3d_MultiTexCoord0;}
"""
GRAIN = """
#version 120
uniform vec2 transport;
varying vec2 uv;
float hash(vec2 p){
    vec3 a=fract(p.xyx*.1031);
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
void main(){
    float t=transport.x, frame=floor(t*29.97);
    vec2 cell=floor(uv*vec2(768.,360.));
    float noise=hash(cell+frame);
    float row=hash(vec2(cell.y,frame));
    float track=1.-smoothstep(.001,.019,abs(uv.y-fract(.31+t*.113)));
    float sync=1.-smoothstep(.012,.041,uv.y);
    float line=.046+.045*cos(gl_FragCoord.y*3.14159);
    float fleck=step(.994,row)*step(.79,hash(vec2(floor(cell.x*.12),cell.y)+frame));
    float light=noise*noise*(.067+.085*track+.32*sync+.065*transport.y)+.28*fleck;
    float dark=line+.22*pow(length(uv-.5)*1.42,4.);
    gl_FragColor=vec4(vec3(.82,.93,1.)*light/(dark+light+.0001),min(1.,light+dark));
}
"""


class TitleTape:
    def __init__(self, menu, main):
        self.game=menu.game
        self.quad=None
        self.shader=None
        self.hit=0
        self.osd=main.attach_new_node("VHS display")
        self.grain=card(self.game.render2d,"tape noise",(-1,1,-1,1),(1,1,1,1))
        self.grain.set_bin("fixed",42)
        self.grain.set_depth_test(False)
        self.grain.set_depth_write(False)
        self.grain.set_shader(Shader.make(Shader.SL_GLSL,VERT,GRAIN))
        self.grain.hide()
        def caption(value,x,z,size=.066,right=False):
            node=menu.text(self.osd,value,x,z,size,(.89,.98,.96,1),3,
                           TextNode.A_right if right else TextNode.A_left).node()
            node.set_shadow(.046,.048)
            node.set_shadow_color(.012,.018,.025,1)
            return node
        caption("PLAY", -1.445,.814,.076)
        from ui.title_art import icon
        arrow=card(self.osd,"playback",(-1.24,-1.16,.813,.877),(.89,.98,.96,1))
        arrow.set_texture(icon("Play"))
        self.counter=caption("",1.444,.814,.075,True)
        caption("11:58 PM",1.444,-.746,.062,True)
        caption("DEC 24 2024",1.444,-.836,.068,True)
        for side in (-1,1):
            for edge in (-1,1):
                x,z=1.528*side,.902*edge
                color=(.86,.96,.93,.68)
                card(self.osd,"finder",(x-.066,x+.066,z-.003,z+.003),color)
                card(self.osd,"finder",(x+.066*side-.003,x+.066*side+.003,
                                         min(z,z*.885),max(z,z*.885)),color)

    def show(self,visible):
        if not visible:
            self.osd.hide()
            self.grain.hide()
            if self.quad is not None:
                if self.quad.get_shader()==self.shader:
                    self.quad.set_shader(self.original)
                self.quad.clear_shader_input("transport")
                self.quad=None
            return
        self.osd.show()
        self.grain.show()
        self.hit=.9
        self.update(0)

    def update(self,dt):
        quad=self.game.lighting.pipeline._post_process_quad
        if quad!=self.quad or quad.get_shader()!=self.shader:
            self.quad=quad
            self.original=quad.get_shader()
            if self.shader is None:
                self.shader=Shader.make(Shader.SL_GLSL,self.original.get_text(Shader.ST_vertex),SCENE)
            quad.set_shader(self.shader)
        t=self.game.menu_time
        self.hit=max(0,self.hit-dt*5)
        quiet=self.game.settings["reduce_flash"]
        signal=(0.,0.) if quiet else (float(t),self.hit)
        quad.set_shader_input("transport",*signal)
        self.grain.set_shader_input("transport",*signal)
        frame=int(t*30)
        self.counter.set_text(f"SP  {frame//108000:02}:{frame//1800%60:02}:{frame//30%60:02}:{frame%30:02}")
