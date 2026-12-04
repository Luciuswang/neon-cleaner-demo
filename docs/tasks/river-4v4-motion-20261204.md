# Riverfall friend rooms: movement and frame stalls

Task `river-4v4-motion-20261204`; web-only. Branch `codex/character-continuity-pipeline`. The hosted Tencent room exchanges inputs and snapshots; the host browser retains all match authority. Do not change the server, packet contract, combat rules, map, or art.

Baseline: two independently launched Chromium instances on one RTX 5070, one desktop profile and one mobile touch profile. With two moving, firing human-controlled seats and six AI, PC-host guest fresh snapshot interval was 314 ms median and 624 ms p95; the guest frame loop averaged 58.9 Hz but had a 350 ms gap. Changing the polling delay locally did not remove that gap. This is not a physical-phone or campus-network benchmark.

Acceptance: keep room/solo workflows intact; improve guest input-to-visible-motion, preserve collision and host authority; capture long frames without uploading device data. Test PC and touch guest directions, measure actual input and host-observed movement, separate frame pacing from connection metrics. Preserve the existing public endpoints. Real iPhone sustained 60 FPS is a separate field gate.

The Gateway reported `claude-fable-5-2` for guest prediction, frame diagnostics, independent review and silent audio preparation. Sanitized receipts are in the matching QA directory; these are not independently verified upstream billing records. Local prediction checks map collision and ground height; remote actors interpolate rather than extrapolate. Health and hits remain authoritative. No change to poll frequency, relay deployment or art.

The first-input stall reproduced: one AudioContext constructor took 360 ms on desktop and 361 ms in the touch profile. The guest gap was 367.6 ms, with 363.5 ms between render calls. Squads now prepare one silent context before lobby attachment; only a gesture resumes it. A mock verified no early resume, idempotence and retry when early construction is refused. With a PC host, guest joystick-to-first-displacement was 46 ms (baseline sample 1348 ms); the guest saw no gap over 100 ms in that 18-second sample. The host still had a 192 ms hitch.

`dorm.html?perf=1` enables an optional timing overlay on the device opening that URL. No diagnostics are uploaded or added to friend invites. Use `qa/room-frame-probe.cjs` with `PLAYWRIGHT_CORE` and optionally `CHROME_BIN`; `phone` selects touch-profile hosting, `public` selects the deployed endpoints. Rules, opening layout and 9 room-service checks passed. Existing changes in the unrelated private UE vault were preserved.
