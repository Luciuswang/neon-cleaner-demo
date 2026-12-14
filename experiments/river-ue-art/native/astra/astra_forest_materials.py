"""Lit forest materials and wind on tropical foliage in world space."""
import hashlib

from concept_canopy_shape import NOISE


ROOT = '/Game/RiverAstra/AF_Forest'
WORLD = 'float3 W=WSDemote(GetWorldPosition(Parameters));\n'

# Opposite leaflet pairs, staggered to either side of the rachis. The side
# lobes have an actual taper to the tips. Separate terminal leaves are solid.
MASK = """
if (UV.x<0. || UV.y>1.5) return 1.;
float side=frac(UV.x)-.5;
float x=abs(side)*2.;
float t=UV.y;
float band=floor(UV.x);
float leafCount=6.+fmod(band,3.);
float row=(t-x*(.142+.066*t)+.027*side)*leafCount;
float id=floor(row);
float across=abs(frac(row)-.5);
float radius=(.86+.125*sin(id*17.21+band*2.8+sign(side)))*
             (.54+.57*sin(3.141593*saturate((id+.43)/leafCount)));
float q=x/max(.15,radius);
float edge=.43*sqrt(saturate(4.*q*(1.-q)))+.077*(1.-q);
float leaf=min(min(edge-across,1.-q),min(row,leafCount-row));
float rib=.022*(1.-t)+.007-x;
float tip=1.-(t-.876)*(t-.876)*67.24-x*x*19.;
return max(rib,max(leaf,tip))>0.?1.:0.;
"""

CANOPY = WORLD + """
float v=UV.y;
float x=abs(frac(UV.x)-.5)*2.;
float clump=.5+.24*sin(dot(W,float3(.0047,-.0061,.0032)))+
                  .26*sin(dot(W,float3(.012,.0061,.0014)));
float grain=sin(W.x*.31+W.y*.217+W.z*.18)*sin(W.z*.089-W.x*.19);
if(UV.x<0.) {
 float groove=sin(dot(W,float3(.78,.51,.007))+grain*.39);
 return lerp(float3(.034,.021,.013),float3(.105,.081,.050),
             saturate(.26+.46*clump+.14*grain+.18*groove));
}
float b=floor(UV.x);
float row=(v-x*(.142+.066*v)+.027*(frac(UV.x)-.5))*(6.+fmod(b,3.));
float rib=1.-smoothstep(.008,.037,x);
float vein=1.-smoothstep(.009,.073,abs(frac(row)-.5));
float seed=.5+.5*sin(floor(row)*13.42+b*4.61);
float growth=saturate(b*.077+.30*clump+.18*seed+.052*grain-.09);
float3 pigment=lerp(float3(.017,.037,.014),float3(.075,.122,.026),growth);
pigment=lerp(pigment,float3(.148,.175,.041),smoothstep(.74,1.,growth)*.73);
return pigment*(.78+.18*saturate(v)+.17*vein+.13*rib+.21*seed);
"""

MOUNTAIN = WORLD + NOISE + """
float patch=q.n(W/2160.+13.1);
float stand=q.n(W/641.);
float bunch=q.n(W/265.+6.);
float crown=q.n(W/133.+11.);
float leaf=q.n(W/71.+18.);
float fold=q.n(W/5400.+3.);
float z=saturate(.33*patch+.24*stand+.23*bunch+.24*crown+.12*leaf+.30*fold-.24);
float3 c=lerp(float3(.006,.018,.014),float3(.036,.066,.026),smoothstep(.26,.71,z));
c=lerp(c,float3(.078,.101,.031),smoothstep(.66,.89,z));
return c*(.50+.60*smoothstep(.29,.67,.55*crown+.45*leaf));
"""

# Height derivative in world coordinates projected onto the slope. Apparent
# ridges and depressions respond to the map's real sun from every direction.
RELIEF = WORLD + NOISE + """
float3 p=W/380., r=W/129.+4.1;
float h=q.n(p)+.61*q.n(r);
float3 g=float3(q.n(p+float3(.12,0,0))+.61*q.n(r+float3(.35,0,0)),
                q.n(p+float3(0,.12,0))+.61*q.n(r+float3(0,.35,0)),
                q.n(p+float3(0,0,.12))+.61*q.n(r+float3(0,0,.35)))-h;
float3 n=normalize(Parameters.TangentToWorld[2]);
return normalize(n-(g-dot(g,n)*n)*2.9);
"""

PINNA = WORLD + """
float x=abs(UV.x-.5)*2.;
float y=UV.y;
float age=.5+.24*sin(dot(W,float3(.015,.006,.007)))+.26*sin(W.y*.023+W.x*.005);
float grade=saturate(.27*age+.23*y+.57*VC.g-.14);
float vein=1.-smoothstep(.015,.079,x);
float3 c=lerp(float3(.021,.046,.012),float3(.089,.139,.028),grade);
float dry=smoothstep(.85,1.,y)*smoothstep(.46,.78,age);
c=lerp(c,float3(.113,.074,.019),.62*dry);
return c*(1.+vein*.38+.06*cos(37.*x+5.*y))*TINT;
"""

BANANA = WORLD + """
float x=abs(UV.x-.5)*2.;
float y=UV.y;
float row=(y-.111*x+.014*sin(7.*x+16.*y))*58.;
float vein=1.-smoothstep(.04,.21,abs(frac(row)-.5));
float aging=.5+.24*sin(16.*y+6.*x)+.26*cos(W.x*.014+W.y*.012+W.z*.019);
float3 c=lerp(float3(.013,.041,.008),float3(.072,.121,.016),
              saturate(.37*aging+.57*VC.g+.2*y-.17));
c*=.88+.17*vein+.08*sin(row*.41);
c+=float3(.027,.009,.002)*x*x*x;
return lerp(c,float3(.114,.145,.036),1.-smoothstep(.009,.034,x))*TINT;
"""

BARK = """
float scars=saturate((VC.g-.65)/.31);
float mottling=.5+.21*cos(35.*UV.y+6.283185*UV.x)+.20*sin(183.*UV.y-25.13274*UV.x);
float fiber=.5+.5*cos(6.283185*UV.x*54.+2.*sin(13.*UV.y));
float3 wood=lerp(float3(.038,.027,.016),float3(.148,.115,.082),mottling);
return wood*(.48+.55*scars+.14*fiber);
"""
SCAN = """
float s=saturate((VC.g-.65)/.31);
float moss=(1.-smoothstep(.05,.28,UV.y))*(.6+.39*sin(UV.x*18.84956+UV.y*12.));
float3 dry=A.rgb*float3(.60,.56,.51)*(.72+.36*s);
return lerp(dry,dry*float3(.58,.79,.52),moss);
"""


def materials(u):
    e, ed = u.EditorAssetLibrary, u.MaterialEditingLibrary
    props, out = u.MaterialProperty, u.CustomMaterialOutputType
    scan = {}
    for k, suffix in (('A', 'diff'), ('N', 'nor_dx')):
        path = '/Game/RiverNative/BarkScans/palm_tree_bark_'+suffix+'_2k'
        if e.does_asset_exist(path):
            tex = e.load_asset(path)
            if isinstance(tex, u.Texture2D):
                scan[k] = tex

    def create(kind, code, roughness, specular, foliage=False, mask='', normal='', scanned=False):
        breeze = (kind.startswith(('Palm','Banana')) and foliage)
        sig = repr(('AF6' if breeze else 'AF5', code, roughness, specular, foliage, mask, normal, scanned))
        name = 'AF_M_'+kind+'_'+hashlib.sha256(sig.encode()).hexdigest()[:12]
        path = ROOT+'/'+name
        if e.does_asset_exist(path):
            m = e.load_asset(path)
            if not isinstance(m, u.Material) or str(e.get_metadata_tag(m, 'AFGraph')) != name:
                raise RuntimeError('Unexpected or incomplete forest material '+path)
            return m
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, u.Material, u.MaterialFactoryNew())
        if not m:
            raise RuntimeError('Cannot create '+path)
        m.set_editor_property('used_with_instanced_static_meshes', True)
        m.set_editor_property('used_with_nanite', True)
        m.set_editor_property('two_sided', foliage)
        m.set_editor_property('tangent_space_normal', not normal)
        if mask:
            m.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED)
        if foliage:
            m.set_editor_property('shading_model', u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)

        def node(cls, x, y):
            return ed.create_material_expression(m, cls, x, y)

        def bind(expr, prop):
            if not ed.connect_material_property(expr, '', prop):
                raise RuntimeError('Forest material output failed '+str(prop))

        def wire(src, dst, pin):
            if not ed.connect_material_expressions(src, '', dst, pin):
                raise RuntimeError('Forest pin failed '+pin)

        def custom(body, params, y, scalar=False):
            c = node(u.MaterialExpressionCustom, -430 if y == 0 else -230, y)
            pins = []
            for key in params:
                p = u.CustomInput()
                p.set_editor_property('input_name', key)
                pins.append(p)
            c.set_editor_property('inputs', pins)
            c.set_editor_property('code', body)
            c.set_editor_property('output_type', out.CMOT_FLOAT1 if scalar else out.CMOT_FLOAT3)
            for key, src in params.items():
                wire(src, c, key)
            return c

        inputs = {}
        if 'UV.' in code:
            inputs['UV'] = node(u.MaterialExpressionTextureCoordinate, -1060, 0)
        if 'VC.' in code:
            inputs['VC'] = node(u.MaterialExpressionVertexColor, -1060, 160)
        if WORLD in code:
            inputs['P'] = node(u.MaterialExpressionWorldPosition, -1060, 320)
        if scanned:
            tc = node(u.MaterialExpressionTextureCoordinate, -1100, 550)
            tc.set_editor_property('v_tiling', 3.)
            for i, key in enumerate(('A', 'N')):
                sample = node(u.MaterialExpressionTextureSample, -795, 450+i*240)
                sample.set_editor_property('texture', scan[key])
                st = u.MaterialSamplerType
                sample.set_editor_property('sampler_type', st.SAMPLERTYPE_COLOR if not i else st.SAMPLERTYPE_NORMAL)
                wire(tc, sample, 'UVs')
                if key == 'A':
                    inputs['A'] = sample
                else:
                    bind(sample, props.MP_NORMAL)
        pigment = custom(code, inputs, 0)
        bind(pigment, props.MP_BASE_COLOR)
        if breeze:
            clock=node(u.MaterialExpressionTime,-1060,980)
            clock.set_editor_property('ignore_pause',True)
            # Smooth spatial bending shared by the leaf blade and its supporting rib.
            wind=custom("""
                float pulse=dot(P.xy,float2(.0024,.0015))-T*1.37;
                float sway=sin(pulse)+.38*sin(2.21*pulse-.76*T+P.z*.013);
                float ripple=sin(.062*P.y-.027*P.x+.045*P.z-4.7*T);
                float envelope=smoothstep(65.,395.,P.z);
                return envelope*float3(2.45*sway,1.21*sway+.23*ripple,.45*sway+.49*ripple);
                """,{'P':inputs['P'],'T':clock},940)
            bind(wind,props.MP_WORLD_POSITION_OFFSET)
        if foliage:
            sub = ('return C*float3(.97,1.12,.52);' if kind.startswith('Palm')
                   else 'return C*float3(.68,.80,.42);')
            pins = {'C': pigment}
            if mask:
                pins['UV'] = inputs['UV']
                sub = 'if (UV.x<0.) return float3(0.,0.,0.); '+sub
            bind(custom(sub, pins, 200), props.MP_SUBSURFACE_COLOR)
        if mask:
            bind(custom(mask, {'UV': inputs['UV']}, 380, True), props.MP_OPACITY_MASK)
        if normal:
            bind(custom(normal, {'P': inputs['P']}, 200), props.MP_NORMAL)
        for j, (prop, value) in enumerate(((props.MP_ROUGHNESS, roughness), (props.MP_SPECULAR, specular))):
            scalar = node(u.MaterialExpressionConstant, -230, 560+100*j)
            scalar.set_editor_property('r', value)
            bind(scalar, prop)
        ed.recompile_material(m)
        e.set_metadata_tag(m, 'AFGraph', name)
        if not e.save_loaded_asset(m, False):
            raise RuntimeError('Cannot save '+path)
        return m

    use_scan = len(scan) == 2
    result = {
        'tree': create('Canopy', CANOPY, .84, .14, True, MASK),
        'range': create('Range', MOUNTAIN, .91, .13, normal=RELIEF),
        'bark': create('PalmBark', SCAN if use_scan else BARK, .9, .1, scanned=use_scan),
        'rib': create('Rachis', 'return float3(.094,.095,.026)*(.32+.72*VC.g);', .86, .13),
    }
    for name, body in (('Palm', PINNA), ('Banana', BANANA)):
        for age, tint in (('Mature', '1.'), ('Young', 'float3(1.69,1.32,1.11)')):
            result[name+age] = create(name+age, body.replace('TINT', tint), .79, .16, True)
    return result, use_scan
