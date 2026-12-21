"""A short ink silhouette made from the live HDR frame, below the UI."""
from panda3d.core import Shader

INK = """
#version 120
uniform sampler2D tex;
uniform float exposure;
uniform float strength;
varying vec2 v_texcoord;
void main(){
    vec2 p=v_texcoord;
    vec3 x=max(vec3(0.),texture2D(tex,p).rgb*exposure-.004);
    vec3 c=x*(6.2*x+.5)/(x*(6.2*x+1.7)+.06);
    float l=dot(c,vec3(.299,.587,.114));
    float edge=length(vec2(dFdx(l),dFdy(l)));
    vec3 ink=mix(vec3(.016,.004,.009),vec3(.85,.094,.023),smoothstep(.31,.35,l));
    ink+=vec3(.98,.63,.32)*smoothstep(.035,.13,edge);
    gl_FragColor=vec4(mix(c,ink,strength),1.);
}
"""


class Impact:
    def __init__(self, game):
        self.game = game
        self.quad = self.shader = None

    def show(self, amount):
        if amount <= 0 or self.game.settings["reduce_flash"]:
            if self.quad is not None:
                if self.quad.get_shader() == self.shader:
                    self.quad.set_shader(self.original)
                self.quad.clear_shader_input("strength")
                self.quad = None
            return
        if self.quad is None:
            self.quad = self.game.lighting.pipeline._post_process_quad
            self.original = self.quad.get_shader()
            if self.shader is None:
                self.shader = Shader.make(Shader.SL_GLSL,self.original.get_text(Shader.ST_vertex),INK)
            self.quad.set_shader(self.shader)
        self.quad.set_shader_input("strength", float(amount))
