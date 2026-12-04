import {reloadProgress} from './combat-controls.js';

const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export function sampleTrack(keys, phase) {
 if (phase <= keys[0][0]) return keys[0].slice(1);
 for (let i = 1; i < keys.length; i++) {
  if (phase > keys[i][0]) continue;
  const a = keys[i - 1], b = keys[i];
  const u = clamp((phase - a[0]) / (b[0] - a[0])), t = u * u * (3 - 2 * u);
  return a.slice(1).map((value, k) => value + (b[k + 1] - value) * t);
 }
 return keys.at(-1).slice(1);
}

// Fixed-length two-bone IK. The pole fixes bend direction at nearly straight
// configurations. Targets outside the physical workspace are clamped, not scaled.
export function solveArm(T, shoulder, homeElbow, homeWrist, requested) {
 const upper = shoulder.distanceTo(homeElbow), lower = homeElbow.distanceTo(homeWrist);
 const axis = requested.clone().sub(shoulder);
 const distance = clamp(axis.length(), Math.abs(upper - lower) + 1e-5, upper + lower - 1e-5);
 if (axis.lengthSq() < 1e-12) axis.copy(homeWrist).sub(shoulder);
 axis.normalize();
 const along = (upper * upper - lower * lower + distance * distance) / (2 * distance);
 const height = Math.sqrt(Math.max(0, upper * upper - along * along));
 const pole = homeElbow.clone().sub(shoulder);
 pole.addScaledVector(axis, -pole.dot(axis));
 if (pole.lengthSq() < 1e-10) pole.set(-1, -.5, 0).addScaledVector(axis, axis.x + axis.y * .5);
 pole.normalize();
 const elbow = shoulder.clone().addScaledVector(axis, along).addScaledVector(pole, height);
 const wrist = shoulder.clone().addScaledVector(axis, distance);
 return {elbow, wrist, upper, lower, reachError: wrist.distanceTo(requested)};
}

export function createReloadPose(T, root, magazine) {
 const mesh = root.getObjectByName('source-fabric-articulated-held-arms');
 const rig = mesh?.userData.reloadRig;
 if (!mesh || !rig || !magazine) throw Error('Visible reload needs the retained articulated arm data');
 const position = mesh.geometry.attributes.position, normal = mesh.geometry.attributes.normal;
 position.setUsage(T.DynamicDrawUsage);normal.setUsage(T.DynamicDrawUsage);
 const base = position.array.slice(), baseNormals = normal.array.slice();
 const home = magazine.position.clone(), homeQ = magazine.quaternion.clone();
 const grip = magazine.getObjectByName('MagazineGripSocket') || magazine;
 root.updateWorldMatrix(true, true);
 const contact = mesh.worldToLocal(grip.getWorldPosition(new T.Vector3()));
 const handHome = rig.wrist.clone(), palmOffset = rig.palm.clone().sub(handHome);
 // Palm closes on the left face of the magazine, not at its central axis.
 const palmSide = new T.Vector3(-.013, .014, .015);
 const gripTurn = new T.Quaternion(), xAxis = new T.Vector3(1,0,0);

 const upperHome = rig.elbow.clone().sub(rig.shoulder).normalize();
 const foreHome = handHome.clone().sub(rig.elbow).normalize();
 const replacement = magazine.clone(true); replacement.name = 'reload-replacement-magazine';
 magazine.parent.add(replacement); replacement.visible = false;
 const qUpper = new T.Quaternion(), qFore = new T.Quaternion(), qHand = new T.Quaternion();
 // Joint transitions blend rotations (sign-aligned nlerp) about the shared
 // joint, not linearly blended positions, so cuff and elbow keep their volume.
 const qMix = new T.Quaternion(), qForeU = new T.Quaternion(), qHandF = new T.Quaternion();
 const mix = (p, r, t) => qMix.set(p.x+(r.x-p.x)*t, p.y+(r.y-p.y)*t, p.z+(r.z-p.z)*t, p.w+(r.w-p.w)*t).normalize();
 const v = new T.Vector3(), moved = new T.Vector3(), sum = new T.Vector3();
 // Contact solve: the support hand is driven by the animated magazine grip
 // socket, re-expressed in arm-mesh space every frame, never by a second
 // authored track. Wrist deviation is limited about the solved neutral grip.
 const zAxis = new T.Vector3(0,0,1);
 const maxReach = (rig.shoulder.distanceTo(rig.elbow) + rig.elbow.distanceTo(handHome)) * .97;
 const maxSwing = 45*Math.PI/180, maxTwist = 60*Math.PI/180, forearmTwistShare = .7;
 const contactTrack = Object.freeze([[0, 0], [.08, 0], [.21, 1], [.85, 1], [1, 0]]);
 const mRel = new T.Matrix4(), gP = new T.Vector3(), gQ = new T.Quaternion(), gS = new T.Vector3();
 const qDelta = new T.Quaternion(), qDesired = new T.Quaternion(), qContact = new T.Quaternion();
 const qRel = new T.Quaternion(), qSwing = new T.Quaternion(), qTwist = new T.Quaternion(), qTmp = new T.Quaternion(), qLocal = new T.Quaternion();
 const palmTarget = new T.Vector3(), wTmp = new T.Vector3(), travelOffset = new T.Vector3();
 function gripInMesh() {
  magazine.updateWorldMatrix(true, true); mesh.updateWorldMatrix(true, false);
  mRel.copy(mesh.matrixWorld).invert().multiply(grip.matrixWorld).decompose(gP, gQ, gS);
 }
 gripInMesh();
 const gripHomeInv = gQ.clone().invert();
 // Moves the magazine by a scaled share of its authored travel and derives
 // the palm target/orientation from the socket's actual pose in mesh space.
 function place(pull, side, roll, s) {
  magazine.position.copy(home).add(travelOffset.set(side*s, -pull*s, 0));
  magazine.quaternion.copy(homeQ).multiply(qTmp.setFromAxisAngle(zAxis, roll*s));
  gripInMesh();
  qDelta.copy(gQ).multiply(gripHomeInv);
  qDesired.copy(qDelta).multiply(gripTurn);
  palmTarget.copy(palmSide).applyQuaternion(qDelta).add(gP);
 }
 const wristFor = q => wTmp.copy(palmOffset).applyQuaternion(q).negate().add(palmTarget);
 // Neutral wrist: the hand-to-forearm rotation of the solved home-contact pose
 // under a relaxed grip turn. Of the 35-50 degree turns, the reachable one that
 // keeps the wrist nearest its baked relation to the forearm is kept.
 const qNeutral = new T.Quaternion(), qNeutralInv = new T.Quaternion();
 let gripTurnDegrees = 42.5, neutralAngle = 0, bestCost = Infinity;
 for (let degrees = 35; degrees <= 50; degrees += 2.5) {
  gripTurn.setFromAxisAngle(xAxis, degrees*Math.PI/180); place(0, 0, 0, 0);
  const wrist = wristFor(qDesired), reachable = wrist.distanceTo(rig.shoulder) <= maxReach;
  const arm = solveArm(T, rig.shoulder, rig.elbow, handHome, wrist);
  qTmp.setFromUnitVectors(foreHome, v.copy(arm.wrist).sub(arm.elbow).normalize()).invert().multiply(qDesired);
  const angle = 2*Math.acos(clamp(Math.abs(qTmp.w))), cost = angle + (reachable ? 0 : Math.PI);
  if (cost < bestCost) { bestCost = cost; neutralAngle = angle; gripTurnDegrees = degrees; qNeutral.copy(qTmp); }
 }
 gripTurn.setFromAxisAngle(xAxis, gripTurnDegrees*Math.PI/180); qNeutralInv.copy(qNeutral).invert();
 const idleContact = Object.freeze({weight:0,engaged:false,palmError:0,travelScale:1,wristSwingDegrees:0,wristTwistDegrees:0,forearmTwistDegrees:0,swingLimited:false,twistLimited:false});
 let wasActive = false, lastPhase = 0, maximumLengthError = 0;
 let last = {stage: 'held', phase: 0, contact: idleContact, upperLengthError: 0, foreLengthError: 0, reachError: 0};
 const labels = p => p < .16 ? 'release-support' : p < .28 ? 'grasp-magazine'
  : p < .43 ? 'remove-magazine' : p < .58 ? 'retrieve-replacement'
  : p < .76 ? 'insert-magazine' : p < .86 ? 'seat-magazine' : 'return-to-grip';
 function update(remaining) {
  const active = remaining > 0, phase = reloadProgress(remaining);
  if (!active) {
   if (wasActive) {
    position.array.set(base); normal.array.set(baseNormals);
    position.needsUpdate = normal.needsUpdate = true;
   }
   magazine.position.copy(home); magazine.quaternion.copy(homeQ); magazine.visible = true;
   replacement.visible = false; wasActive = false; lastPhase = 0;
   last = {...last, stage: 'held', phase: 0, contact: idleContact, wrist: handHome.toArray(), upperLengthError: 0, foreLengthError: 0, reachError: 0};
   return;
  }
  const [pull, side, roll] = sampleTrack([
   [0,0,0,0],[.24,0,0,0],[.40,.18,-.018,-.10],
   [.48,.34,-.035,-.16],[.56,.30,-.018,-.06],
   [.73,0,0,0],[1,0,0,0]
  ], phase);
  // Deep magazine travel is shortened just enough to keep the gripping hand
  // inside the arm's fixed-length workspace, so contact never detaches.
  let travel = 1;
  place(pull, side, roll, 1);
  if (wristFor(qDesired).distanceTo(rig.shoulder) > maxReach) {
   let lo = 0, hi = 1;
   for (let k = 0; k < 12; k++) {
    travel = (lo + hi) / 2; place(pull, side, roll, travel);
    if (wristFor(qDesired).distanceTo(rig.shoulder) > maxReach) hi = travel; else lo = travel;
   }
   travel = lo; place(pull, side, roll, travel);
  }

  // Swap while both magazines and the left hand are below the view. A fresh
  // instance returns with the hand; the old magazine never teleports on-screen.
  const newMag = phase >= .50;
  magazine.visible = !newMag || phase >= .76;
  replacement.visible = newMag && phase < .76;
  replacement.position.copy(magazine.position); replacement.quaternion.copy(magazine.quaternion);
  if (phase >= .76) { magazine.position.copy(home); magazine.quaternion.copy(homeQ); }
  // Contact weight: eased entry before the grasp, eased release after seating.
  const [w] = sampleTrack(contactTrack, phase);

  // The full-contact pose is solved first and the eased weight blends toward it,
  // so limits and diagnostics describe the grasp itself, not a mid-blend.
  const target = new T.Vector3();
  let solved, swing = 0, twist = 0, rawSwing = 0, rawTwist = 0;
  qContact.copy(qDesired);
  // Orientation limits depend on the forearm, which depends on the wrist
  // target, which depends on orientation: a few fixed-point passes settle it.
  for (let k = 0; k < 6; k++) {
   target.copy(wristFor(qContact));
   solved = solveArm(T, rig.shoulder, rig.elbow, handHome, target);
   if (k === 5) break;
   qFore.setFromUnitVectors(foreHome, v.copy(solved.wrist).sub(solved.elbow).normalize());
   qRel.copy(qFore).invert().multiply(qDesired).multiply(qNeutralInv);
   if (qRel.w < 0) qRel.set(-qRel.x, -qRel.y, -qRel.z, -qRel.w);
   // Swing-twist of the deviation from the neutral grip, about the forearm axis.
   rawTwist = 2 * Math.atan2(qRel.x*foreHome.x + qRel.y*foreHome.y + qRel.z*foreHome.z, qRel.w);
   qSwing.copy(qRel).multiply(qTmp.setFromAxisAngle(foreHome, rawTwist).invert());
   if (qSwing.w < 0) qSwing.set(-qSwing.x, -qSwing.y, -qSwing.z, -qSwing.w);
   rawSwing = 2 * Math.acos(clamp(qSwing.w));
   twist = clamp(rawTwist, -maxTwist, maxTwist); swing = Math.min(rawSwing, maxSwing);
   if (rawSwing > maxSwing) qSwing.copy(qTmp.identity().slerp(qSwing, maxSwing / rawSwing));
   qLocal.copy(qSwing).multiply(qTwist.setFromAxisAngle(foreHome, twist)).multiply(qNeutral);
   qContact.copy(qFore).multiply(qLocal);
  }

  target.multiplyScalar(w).addScaledVector(handHome, 1 - w);
  solved = solveArm(T, rig.shoulder, rig.elbow, handHome, target);
  qUpper.setFromUnitVectors(upperHome, solved.elbow.clone().sub(rig.shoulder).normalize());
  qFore.setFromUnitVectors(foreHome, solved.wrist.clone().sub(solved.elbow).normalize());
  // Hand orientation follows the animated grip socket within wrist limits;
  // forearm skin takes most of the twist, growing from elbow to cuff. Fingers travel
  // rigidly with the palm; entry and release ease in the forearm's own frame.
  qHand.identity().slerp(qLocal, w);
  const flip = qHand.w < 0 ? -1 : 1;
  const foreTwist = forearmTwistShare * 2 * Math.atan2(flip*(qHand.x*foreHome.x + qHand.y*foreHome.y + qHand.z*foreHome.z), flip*qHand.w);
  qHand.premultiply(qFore).slerp(qContact, w);

  qForeU.copy(qFore); if (qUpper.dot(qFore) < 0) qForeU.set(-qFore.x,-qFore.y,-qFore.z,-qFore.w);
  qHandF.copy(qHand); if (qFore.dot(qHand) < 0) qHandF.set(-qHand.x,-qHand.y,-qHand.z,-qHand.w);
  for (let i = 0; i < position.count; i++) {
   const weights = rig.weights, a = weights[i*3], b = weights[i*3+1], c = weights[i*3+2], weight = a+b+c;
   if (weight < 1e-6) continue;
   v.fromArray(base,i*3); sum.copy(v).multiplyScalar(Math.max(0,1-weight));
   const ft = b ? foreTwist * clamp(moved.copy(v).sub(rig.elbow).dot(foreHome) / solved.lower) * b / weight : 0;
   if (ft) v.sub(rig.elbow).applyQuaternion(qTwist.setFromAxisAngle(foreHome, ft)).add(rig.elbow);
   let q = null, from = rig.elbow, to = solved.elbow;
   if (!c) q = !b ? qUpper : !a ? qFore : mix(qUpper, qForeU, b/(a+b));
   else if (!a) { from = handHome; to = solved.wrist; q = !b ? qHand : mix(qFore, qHandF, c/(b+c)); }
   if (q) sum.addScaledVector(moved.copy(v).sub(from).applyQuaternion(q).add(to),weight);
   if (!q && a) sum.addScaledVector(moved.copy(v).sub(rig.shoulder).applyQuaternion(qUpper).add(rig.shoulder),a);
   if (!q && b) sum.addScaledVector(moved.copy(v).sub(rig.elbow).applyQuaternion(qFore).add(solved.elbow),b);
   if (!q && c) sum.addScaledVector(moved.copy(v).sub(handHome).applyQuaternion(qHand).add(solved.wrist),c);
   position.setXYZ(i,sum.x,sum.y,sum.z);
   v.fromArray(baseNormals,i*3); sum.copy(v).multiplyScalar(Math.max(0,1-weight));
   if (ft) v.applyQuaternion(qTwist);
   if(q)sum.addScaledVector(moved.copy(v).applyQuaternion(q),weight);
   if(!q&&a)sum.addScaledVector(moved.copy(v).applyQuaternion(qUpper),a);
   if(!q&&b)sum.addScaledVector(moved.copy(v).applyQuaternion(qFore),b);
   if(!q&&c)sum.addScaledVector(moved.copy(v).applyQuaternion(qHand),c);
   sum.normalize();normal.setXYZ(i,sum.x,sum.y,sum.z);
  }
  position.needsUpdate = normal.needsUpdate = true;
  const upperError = Math.abs(rig.shoulder.distanceTo(solved.elbow)-solved.upper);
  const foreError = Math.abs(solved.elbow.distanceTo(solved.wrist)-solved.lower);
  maximumLengthError = Math.max(maximumLengthError,upperError,foreError);
  last = {stage:labels(phase),phase,
   contact:{weight:w,engaged:w>=.999,palmError:v.copy(palmOffset).applyQuaternion(qHand).add(solved.wrist).distanceTo(palmTarget),
    travelScale:travel,wristSwingDegrees:swing*180/Math.PI,wristTwistDegrees:twist*180/Math.PI,forearmTwistDegrees:foreTwist*180/Math.PI,
    swingLimited:rawSwing>maxSwing,twistLimited:Math.abs(rawTwist)>maxTwist,
    gripSocket:gP.toArray(),palmTarget:palmTarget.toArray()},wrist:solved.wrist.toArray(),requestedWrist:target.toArray(),
   upperLengthError:upperError,foreLengthError:foreError,reachError:solved.reachError,
   magazineOffset:magazine.position.clone().sub(home).toArray(),replacementVisible:replacement.visible};
  wasActive = true; lastPhase = phase;
 }
 return {update,info(){return {...last,maximumLengthError,lastPhase,revision:'reload-joint-rotation-blend-v2',jointBlend:'sign-aligned quaternion nlerp about shared elbow/wrist joints',
  contactRevision:'socket-neutral-wrist-v2',
  anchors:{shoulder:rig.shoulder.toArray(),elbow:rig.elbow.toArray(),wrist:handHome.toArray(),palm:rig.palm.toArray(),magGrip:contact.toArray()},
  contactMethod:'palm target from the animated MagazineGripSocket in arm-mesh space; hand held at a solved neutral grip relative to the forearm with limited swing/twist deviation; twist spread along the forearm; magazine travel scaled to stay within reach',
  wristNeutral:{gripTurnDegrees,neutralWristDegrees:neutralAngle*180/Math.PI},
  contactLimits:{maxSwingDegrees:45,maxTwistDegrees:60,maxReach,forearmTwistShare},
  sourceRightHandUnchanged:true,sourceAssetsUnchanged:true};},
 dispose(){replacement.removeFromParent();}};
}
