"""Camera-facing sheets of fire behind Santa, a ground wave and airborne masonry."""
from math import sin, cos, pi, atan2, degrees
from panda3d.core import CardMaker, Shader, ColorBlendAttrib, Vec3
from graphics.geometry import box_mesh, surface
from entities.player import smooth

VERT = """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
varying vec2 uv;
void main(){
    gl_Position=p3d_ModelViewProjectionMatrix*p3d_Vertex;
    uv=p3d_MultiTexCoord0;
}
"""
COMMON = """
#version 120
varying vec2 uv;
uniform vec4 phase; // seconds, pressure, discharge, reduced pulses
float hash(vec2 p){
    vec3 v=fract(p.xyx*.1031);
    v+=dot(v,v.yzx+33.33);
    return fract((v.x+v.y)*v.z);
}
float noise(vec2 p){
    vec2 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),
               mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
}
float stripe(float x,float w){return 1.-smoothstep(0.,w,abs(x));}
"""
FLAME = COMMON + """
void main(){
    float t=phase.x, energy=phase.y, blast=phase.z;
    vec2 p=vec2(2.*uv.x-1.,uv.y);
    float y=p.y, x=p.x;
    float v=t*(1.-.62*phase.w);
    vec2 q=vec2(x*17.,y*5.-v*2.7);
    float n=noise(q)+.46*noise(q*2.07)+.21*noise(q*4.1)-.83;
    float taper=smoothstep(.04,.47,y)*(1.-smoothstep(.45,1.,y));
    float h=(.18+.45*taper)*(.27+.73*energy);
    float tongues=abs(sin(34.*x+2.*sin(11.*y-v*3.)+1.6*n));
    float d=(h-abs(x)+n*.29+.05*sin(20.*y+4.*v)-.18*tongues*y)*2.;
    float field=smoothstep(-.16,.025,d);
    float border=stripe(d,.043)+.45*stripe(d-.19,.035);
    float plume=field*(.15+.32*smoothstep(.03,.05,d)+.62*smoothstep(.14,.16,d));
    float fade=smoothstep(0.,.105,y)*(1.-smoothstep(.68,1.,y));
    vec3 fire=mix(vec3(.28,.013,1.36),vec3(1.5,.075,.006),blast);
    vec3 core=mix(vec3(1.24,.65,2.6),vec3(3.6,1.45,.22),blast);
    vec3 color=fire*(plume+border*.55)+core*(border*.35+max(d-.24,0.)*.92);
    // Fractured branching discharges travel up both sides of the body.
    float tick=floor(v*9.);
    float bend=noise(vec2(y*13.,tick))-.5;
    float bolt=abs(x)-h-.07-.22*bend-.095*(noise(vec2(y*57.,tick))-.5);
    float arc=stripe(bolt,.011)+.11*stripe(bolt,.054);
    arc+=stripe(bolt+.24*(y-.54)+.012*sin(84.*y),.005)*smoothstep(.54,.66,y);
    color+=core*arc*2.4*smoothstep(.32,.89,energy)*(1.-.84*phase.w);
    color+=fire*.34*exp(-5.*abs(d))+.16*core*pow(max(0.,1.-abs(x)*1.1),3.);
    float streaks=pow(abs(sin(x*74.+sin(14.*y-v*2.)+.5*n)),22.);
    color+=core*.72*streaks*field*smoothstep(.48,.88,noise(vec2(x*24.,y*3.-v*5.)));
    gl_FragColor=vec4(color*energy*fade*(1.-smoothstep(.78,.99,abs(x))),1.);
}
"""
GROUND = COMMON + """
void main(){
    vec2 p=uv*2.-1.;
    float t=phase.x, r=length(p);
    float a=atan(p.y,p.x);
    float fissure=abs(sin(8.*a+2.4*noise(p*9.)+1.3*noise(p*26.)));
    float wave=max(0.,t-20.)*1.24;
    float crack=stripe(fissure,.11)*smoothstep(.03,.21,r)*(1.-smoothstep(.36,.85,r));
    float ring=stripe(r-wave,.024)+.25*stripe(r-wave,.096)+.4*stripe(r-wave*.71,.016);
    float pool=.18*stripe(r,.65)+.4*stripe(r-.24,.022)+.21*stripe(r-.29,.015);
    vec3 c=mix(vec3(.53,.045,1.8),vec3(2.,.24,.012),phase.z);
    gl_FragColor=vec4(c*phase.y*(pool+crack+ring*phase.z)*(1.-smoothstep(.72,.98,r)),1.);
}
"""


def sheet(root,name,width,height,frag):
    maker=CardMaker(name)
    maker.set_frame(-width/2,width/2,-height/2,height/2)
    plane=root.attach_new_node(maker.generate())
    plane.set_shader(Shader.make(Shader.SL_GLSL,VERT,frag),20)
    plane.set_two_sided(True)
    plane.set_depth_write(False)
    plane.set_bin("transparent",5)
    plane.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                     ColorBlendAttrib.O_one,ColorBlendAttrib.O_one))
    return plane


class Furnace:
    def __init__(self,parent):
        self.root=parent.attach_new_node("lift pressure")
        self.flame=sheet(self.root,"corona",4.4,4.25,FLAME)
        self.floor=sheet(self.root,"shock front",6.4,6.4,GROUND)
        self.floor.set_p(-90)
        # A second expanding front, seen edge-on as the pressure rolls out.
        self.wave=sheet(self.root,"expansion",7.2,7.2,GROUND)
        self.wave.set_p(-90)
        self.stones=[]
        coal=surface("slate",(.075,.051,.05),.8)
        brick=surface("brick dust",(.22,.086,.041),.87)
        for i in range(38):
            size=.025+.072*(i*.618%1)
            rock=box_mesh(self.root,"cinder",(0,0,0),(size,size*.8,size*.57),
                          coal if i%3 else brick)
            self.stones.append(rock)
        self.root.hide()

    def update(self,g,t,origin,energy,release):
        self.root.show()
        # Set the flame behind the actor in each lens, so the silhouette cuts into it.
        diff=g.camera.get_pos(g.render)-origin
        diff.z=0
        diff.normalize()
        self.flame.set_pos(origin-diff*.56+Vec3(0,0,1.63))
        self.flame.set_h(degrees(atan2(diff.x,-diff.y)))
        self.floor.set_pos(origin.x,origin.y,.019)
        self.wave.set_pos(origin.x,origin.y,origin.z+.49+max(0,t-20)*.33)
        if 20<t<21.05:
            self.wave.show()
            self.wave.set_shader_input("phase",float(t),float(energy*(1-smooth((t-20.4)/.65))),
                                       1.,float(g.settings["reduce_flash"]))
        else:
            self.wave.hide()
        self.root.set_shader_input("phase",float(t),float(energy),float(release),
                                   float(g.settings["reduce_flash"]))
        for i,rock in enumerate(self.stones):
            seed=i*.618%1
            rise=smooth((t-6-seed*4)/6.8)
            age=max(0,t-20)
            a=i*2.4+t*.39+2.1*rise
            radius=.68+.65*(i*.36%1)+age*(1.5+seed)
            z=.03+rise*(.28+seed*1.88+.16*sin(t*2+i))+age*(2+seed-4.9*age)
            rock.set_pos(origin.x+radius*sin(a),origin.y+radius*cos(a),max(.03,z))
            rock.set_hpr(i*63+rise*t*51,57*i+t*71,37*t)
            size=smooth((t-5)/2)*(1-smooth((age-.57)/.54))
            rock.set_scale(max(.01,size))
            rock.show() if size>.01 else rock.hide()
