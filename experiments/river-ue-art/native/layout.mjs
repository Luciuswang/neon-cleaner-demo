// Use the actual Riverfall layout. No handwritten copy of gameplay coordinates.
import {writeFileSync} from 'node:fs';
import {MAP,houses,walls,bankScreens,crossings,bufferPlacements} from '../../sunbreak-river-v4/map-layout.js';
const dst=process.argv[2];
if(!dst)throw new Error('Pass a fresh output JSON path');
writeFileSync(dst,JSON.stringify({MAP,houses,walls,bankScreens,crossings,bufferPlacements},null,2),{flag:'wx'});
