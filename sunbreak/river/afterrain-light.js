// Original in-memory sky relighting. Source CC0 HDR remains byte-identical.
// Warp elevation about the horizon, not a sphere rotation that tilts the horizon.
export function lowerSkySun(image,sunPixel,degrees=AFTERRAIN_LIGHT.elevation,tint=AFTERRAIN_LIGHT.tint){
 const {width,height,data}=image,oldElevation=(.5-(Math.floor(sunPixel/width)+.5)/height)*Math.PI;
 const scale=Math.tan(degrees*Math.PI/180)/Math.tan(oldElevation);
 if(!(scale>0&&Number.isFinite(scale)))throw Error('Sky sun must be above the horizon');
 const output=new Float32Array(data.length);
 let peak=-1,newSun=0;
 for(let y=0;y<height;y++){
  const elevation=(.5-(y+.5)/height)*Math.PI;
  const sourceElevation=Math.atan(Math.tan(elevation)/scale);
  const sy=Math.max(0,Math.min(height-1,(.5-sourceElevation/Math.PI)*height-.5)),a=Math.floor(sy),b=Math.min(height-1,a+1),t=sy-a;
  for(let x=0;x<width;x++){
   const dst=(y*width+x)*4,aa=(a*width+x)*4,bb=(b*width+x)*4;
   for(let c=0;c<3;c++)output[dst+c]=(data[aa+c]*(1-t)+data[bb+c]*t)*tint[c];
   output[dst+3]=1;
   const l=output[dst]*.2126+output[dst+1]*.7152+output[dst+2]*.0722;
   if(l>peak){peak=l;newSun=y*width+x}
  }
 }
 return{data:output,sunPixel:newSun,scale};
}

// Shared default-river daylight preset: clear 75-degree near-noon high sun. PC runtime, mobile runtime and
// tools/bake-mobile-maps.mjs all read elevation/sunU/tint/env from here; sun azimuth (sunU) is kept from the earlier morning grade.
// actorLift scales the indirect diffuse on soldier materials and drives their soft camera-side shade bounce in this clear-day mode (see actors.js).
// Clear near-noon grade: subtle warm-peach key (not sunset), moderate exposure, slightly cool blue-violet sky fill and ground bounce for shade.
export const AFTERRAIN_LIGHT=Object.freeze({elevation:75,sunU:.385,tint:Object.freeze([1,.985,.96]),env:1.05,sun:5.4,ambient:2.9,exposure:1.18,sky:.95,actorLift:.45,key:0xffe8d0,skyFill:0xc4d2fc,groundFill:0xa6a8bc});
// One shared uniform for every soldier material; 0 means unchanged lighting. Set by the world's weather code.
export const ACTOR_SHADE_LIFT={value:0};
