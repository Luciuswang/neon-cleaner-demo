# Riverfall: daylight depth, roof stability and reload contact

Web map only; the solo and dorm 4v4 entries share this revision. Keep the approved 75-degree daylight, exposure, earlier demos, map layout and room server unchanged.

The Gateway reported `claude-fable-5-2` for planning, implementation, review and revisions. Sanitized receipts and paired desktop/mobile images are in `experiments/sunbreak-river-v4/qa/river-depth-20261204/`. Model identity and usage are Gateway-reported, not independent upstream billing verification.

- Background-only broken clouds retain blue gaps and do not replace the lighting environment. Deeper unlit building faces, directional tree crowns and darker soldier kit leave sunlit faces and team outline logic intact.
- Darker absorption in the central river keeps the shallows legible. Mud puddles were not reauthored.
- Tile overlap, filtered fine roof texture detail and a timber verge address roof shimmer and the daylight hairline. The verge covers the tile/slab gap on the open edge, not the missing roof half or the triangular gable opening. No added blocking geometry.
- The animated magazine socket drives the support hand. The solved neutral grip and distributed forearm twist replace the independent hand trajectory; reload timing and gameplay are unchanged.

Local web QA: Chromium desktop and touch/mobile render paths both rendered without page or shader errors in the captured runs. Each sampled 41 reload phases through return to idle, 25 exterior roof pan positions and 25 exposed-gable positions. First full grasp did not hit the wrist limits; maximum measured palm error during contact was below 1e-12 in rig units. Captured viewpoints are not an exhaustive shimmer test or a physical iPhone run.

Matched sky-region pixel luminance (0–255), desktop/mobile: 185.4→165.2 / 185.2→161.2. River sample: 99.8→86.4 / 117.5→111.5. Soldier separation from grass increased but remains modest on the mobile profile. Passing geometry checks cover doors, roof breaches, collision rays and draw budgets. The earlier ten-second cold-start target is separate and remains open.

Public verification: Pages PR 33 published source `fc7a63d1732f4672b2423f017f76409f52df0f63`; the public manifest matched. Solo movement and firing passed in both fresh Chromium contexts (mobile touch profile 21.045 s, desktop 32.223 s, one cold sample each, no page errors). Mobile-profile host and desktop guest joined the same room, stayed in the lobby until start, saw the countdown and reached live play with two human-controlled slots and six bots. Both public links were sent to the user's SeaTalk DM with a successful acknowledgement. Next acceptance: physical-phone visual review, especially NPC contrast in grass; the cold-start target remains open.
