import os,numpy as np
from PIL import Image
# Original procedural weathered deck planks: 2 seamless 256x512 sets (BC, N in glTF/OpenGL +Y, ORM with G=rough B=0). Grain runs along V (rows).
D=os.environ.get('RIVER_SURFACE_WORK','');assert os.path.isdir(D),'RIVER_SURFACE_WORK must exist'
W,H=256,512;fx=np.fft.fftfreq(W)[None,:];fy=np.fft.fftfreq(H)[:,None];X,Y=np.meshgrid(np.arange(W),np.arange(H))
def fn(r,sx,sy):
 n=np.fft.ifft2(np.fft.fft2(r.standard_normal((H,W)))*np.exp(-((fx*sx)**2+(fy*sy)**2)*20)).real
 return (n-n.mean())/n.std()
def ss(x,a,b):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
mix=lambda c,t,m:c+(np.array(t)-c)*m[...,None]
def make(seed,dk):
 r=np.random.default_rng(seed);d=fn(r,30,110)*5;kn=np.zeros((H,W))
 for _ in range(3):
  cx,cy,s=r.uniform(45,W-45),r.uniform(0,H),r.uniform(5,9)
  dx=(X-cx+W/2)%W-W/2;dy=((Y-cy+H/2)%H-H/2)*2.4;q=np.hypot(dx,dy)
  d=d+dx*.9*np.exp(-(q/(s*3))**2);kn=np.maximum(kn,np.exp(-(q/s)**2)*(.75+.25*np.cos(q*1.5)))
 x0=np.floor(X+d).astype(int);f=X+d-x0
 wp=lambda a:a[Y,x0%W]*(1-f)+a[Y,(x0+1)%W]*f
 fib=wp(fn(r,.9,70));med=wp(fn(r,3.5,160));bro=fn(r,25,200)
 por=ss(wp(fn(r,.8,22)),1.3,2.2);crk=ss(wp(fn(r,1.1,130)),1.9,2.6);st=ss(wp(fn(r,1.,60)),1.5,2.3)
 wet=ss(fn(r,28,170),.2,1.1);u=X/W;v=Y/H
 foot=np.exp(-((v-.5)/.2)**2)*(.6+.4*ss(fn(r,20,40),-1,1))
 edge=np.exp(-np.minimum(u,1-u)*W/5)*(.5+.5*ss(fn(r,3,30),-1,1));end=np.exp(-np.minimum(v,1-v)*H/14)
 mud=ss(fn(r,9,14),1.9,2.5)*(1-.6*foot)
 c=np.array([.37,.33,.29])*dk*np.clip(1+.1*fib+.07*med+.05*bro,.6,1.4)[...,None]
 c=mix(c,[.5,.49,.47],ss(med,.2,2.2)*.45);c=mix(c,[.55,.52,.47],st*.45);c=mix(c,[.46,.36,.26],foot*.45)
 c=mix(c,[.2,.14,.1],kn*.85);c=mix(c,[.24,.19,.14],mud*.7)
 c=c*((1-.5*por)*(1-.8*crk)*(1-.3*edge-.22*end))[...,None]
 g=c.mean(2,keepdims=True);c=(g+(c-g)*(1+.3*wet[...,None]))*(1-.34*wet[...,None])
 h=(.1*fib+.07*med)*(1-.5*foot)+.2*st-.45*por-.8*crk+.25*kn-.3*edge-.2*end-.1*mud
 gx=(np.roll(h,-1,1)-np.roll(h,1,1))*1.5;gy=(np.roll(h,-1,0)-np.roll(h,1,0))*1.5
 n=np.dstack([-gx,gy,np.ones_like(h)]);n/=np.linalg.norm(n,axis=2,keepdims=True)
 rough=np.clip(.82-.42*wet+.08*por-.12*foot+.1*mud,.3,.95)
 q8=lambda a:np.clip(a*255,0,255).astype(np.uint8)
 return q8(c),q8(n*.5+.5)//4*4+2,np.dstack([np.full((H,W),255,np.uint8),q8(rough)//4*4,np.zeros((H,W),np.uint8)])
R={t:make(s,k) for t,s,k in(('A',11,1.),('B',29,.9))}
def save(nc):
 tot=0
 for t,(c,n,o) in R.items():
  for sfx,im in(('_BC',Image.fromarray(c).quantize(nc,dither=Image.Dither.NONE)),('_N',Image.fromarray(n)),('_ORM',Image.fromarray(o))):
   p=os.path.join(D,'T_RF_Deck_'+t+sfx+'.png');im.save(p,optimize=True);tot+=os.path.getsize(p)
 return tot
nc=160;tot=save(nc)
while tot>700000 and nc>24:nc//=2;tot=save(nc)
assert tot<780000,'texture budget exceeded: %d'%tot
print('deck textures written',D,'albedo colours',nc,'total bytes',tot)
