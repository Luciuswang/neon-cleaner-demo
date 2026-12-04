# Riverfall — all covered interiors and first playable frame

Scope: Riverfall web only, solo and the shared squads scene. No other demo, room service or private UE assets changed.

- Art: shade both intact village huts, the roofed halves of both damaged buildings, and the interiors of both articulated cabins. Leave the open halves and roofless ruins in daylight. Exterior sun and exposure unchanged.
- Matched 800×450 offscreen desktop views, grayscale 0–255 before→after: hut interior 66.0→48.8; west/east cabin 71.6→49.9 and 70.3→49.5; roofed half ruin 89.2→64.7; view through the roof breach 155.1→155.1; outdoor control 140.5→139.9. These are pixel averages from sampled views, not lux or continuous footage.
- Regression: reference timber houses 21/21; village passage/roof/bridge checks pass; buffer-house 40 checks, 16 traversal cases and 174 broadphase ray comparisons, no failures. Original nine static batches retained.
- Startup: earlier module/model discovery, lighter first-look bark/roof maps, deferred decoration and vegetation, deferred tree reflection binding, and memoized navigation queries. The early desktop global cache-priming proposal was not adopted.
- **Ten-second cold-play gate remains open.** Pre-change public Chromium (one fresh context per profile): mobile controls 31.851s / desktop 44.643s. Candidate local cold test: mobile controls 14.806s / desktop 21.348s. These are movement plus ammo decrement, not button-ready. Real iPhone timing unavailable. Next: test the deployed build, then profile the first GPU pass and remaining core CPU work.
- Production and revision receipts: `experiments/sunbreak-river-v4/qa/faststart-interiors-20261204/`, requested/returned `claude-fable-5-2`. Gateway-reported identity/cost only. Phone input emulation is not a device benchmark.

Public verification: Pages PR 32 deployed source `2a121453d49dc8c75c4516daa8e4ba7d8637b883`; the live manifest matched. Fresh Chromium solo navigation to measured movement + ammo decrement: mobile touch profile **19.360 s**, desktop **31.140 s**, one sample each, no page errors. Public two-client 4v4 invitation, countdown, and both clients entering live passed. Both URLs sent to the user's own SeaTalk DM with successful acknowledgement. The ten-second goal has not passed.
