# Task packet: river-noon-countdown-20261202

- Target: Riverfall day and 4v4 rooms on the existing GitHub Pages site.
- Owner: one integrator; Gateway `claude-fable-5-2` plan, gate, HUD/lighting producers, iteration and review. Receipts are provider-reported, not an independent upstream audit.
- User objective: a readable start countdown and stronger clear noon with cool fill so characters under eaves and near stone cover are easier to see.
- Scope: dorm shell, squads HUD, desktop/mobile daylight and baked phone sky; dedicated browser tests. No room protocol, match rule, damage, or map layout changes.
- Delivery gate: verify a real host/guest session with each browser profile as host and a delayed guest. Do not equate Chromium touch emulation with physical iPhone testing.

## Implementation and evidence

The shell and in-game HUD read the existing host snapshot. Round one uses the existing six seconds and later rounds three. While the local scene loads, the shell reflects the iframe's real boot stage plus elapsed time; there is no prediction of when loading will finish.

The principal daylight is at 67 degrees. Hemisphere lighting and material environment response lift the shade, retaining a neutral-warm sun and a cool fill. Desktop HDR relighting and the baked mobile sky use the same preset. The midday pass adds no light, draw or postprocess pass. Eight offscreen, fixed-camera views across desktop and phone rendering profiles are measured. In the stone-cover frame the lower-frame luminance median changed from 31.9 to 77.7 (desktop) and 34.5 to 80.3 (phone), on a 0–255 sRGB scale. This is not a measurement of human target acquisition.

Evidence: `experiments/sunbreak-river-v4/qa/noon-countdown-20261202/`. Paired tests use Chromium browser contexts and real room traffic. The slow-guest test holds the actual mobile scene JavaScript, not room messages. Its first two iterations exposed incorrect test assumptions about the child boot element and second-round warmup; distinguish a rightful later round from replaying round one. Reconnect across a phone process restart and physical-device readability are not certified.

The source checkpoint and public delivery are tracked separately. The unrelated dirty private UE vault is preserved; no private UE assets are needed for this web-only change.

## Release

Published by protected Pages PR 29, source `94ad192`, production `790608d`. Production verified the digest of eight changed front-end resources, the solo entry returned HTTP 200, and the dorm room pair passed in both host directions, including visible warmup and dismissal in live play. Local delayed-guest gates passed with the explicit round check. The personal SeaTalk delivery of both play links and the paired frame link was acknowledged. Verdict: released for playtest; physical handset and out-of-process reconnection checks remain open.
