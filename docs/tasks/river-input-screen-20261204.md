# Riverfall: fullscreen, mouse capture and touch jump

Task: `river-input-screen-20261204`, existing river map only. No art, damage, matchmaking or tick-rate changes.

The dorm shell owns fullscreen in the lobby and in the embedded match. Standalone game entries own their own button. Buttons reflect actual browser fullscreen state; unsupported iPhone browsers get Home Screen guidance. Desktop match capture is a separate deliberate gesture. Capture, hover aim, loss of lock, firing and touch presses have separate paths.

Mobile has a separate jump touch slot. The solo simulation uses the existing vertical physics. Squads handles a press counter at the host, with normal wall collision; observers see height in the existing snapshots. The room relay optionally accepts and advertises this input. An older cloud relay disables guest jumps, rather than misleading players with a client-only effect; hosting on that relay still works.

Gateway: returned `claude-fable-5-2` for production and input QA. Sanitized receipts are under `experiments/sunbreak-river-v4/qa/input-screen-20261204/`, including a failed over-budget integration request that produced no edits. Not independent upstream billing evidence.

Local QA: rules, opening and nine service acceptance checks passed. In separate desktop/touch-profile Chromium instances using the updated loopback relay, the desktop-host test observed actual HTML fullscreen enter/exit, mouse capture, free yaw change 0.96 rad without shooting, first intentional hold and recapture firing. Touch guest moved and jumped with two fingers: host snapshot apex 0.825 m above ground, landing back at 0 m. Solo touch reached 0.80 m and landed. These are not physical iPhone browser-chrome tests.

Production service deployment is a separate gate. The Tencent web terminal required the owner's login; no changes were made to the VM or Mahjong. Once signed in, deploy only the tested Riverfall handler, check advertised capability and repeat a public **phone guest** jump. Verify live Pages release before sending either link.
