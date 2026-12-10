# Riverfall: Tencent mainland mobile-AA cutover (2026-12-10)

## Delivery

- Task `river-cn-aa-release-20261210`; user authorized cutover; existing mainland solo and dorm invite URLs stay the same. No changes to previous demos or GitHub Pages.
- Old static release `15366f792f29` retained. Live static source `e1100c60e43974405c164db1fd91a392ca788dab`. No gameplay code authored in this cutover. Gateway returned `claude-fable-5-2` for the deployment procedure; corrected the proposed flat path to `sunbreak/river` before execution. The checked-in receipt is provider-reported, not an independent upstream billing record.
- Isolated eight-file delta (seven runtime files plus regenerated manifest): SHA-256 `49435575570e6b80632e8d62c9697788bfeccb4a30050febfc27ff46c9e3075d`. Server verified 160 game files, 103 shared files and 150 decoded gzip sidecars.
- Backed up the existing nginx include outside the served tree. Switched only its two static roots, tested configuration, and gracefully reloaded nginx; no room service restart, database or other site changes. Origin checked homepage and Mahjong unchanged. To roll back, restore the backed-up include pointing to `15366f792f29`, validate and gracefully reload; recheck both game paths, homepage and Mahjong.

## Public acceptance

- Solo `https://youkongwa.com/sunbreak/river/`; lobby `https://youkongwa.com/sunbreak/river/dorm.html`.
- Release manifest SHA-256 `3721245dc03fe6ef732e18cf1a6badafa89b33ad302536874bac194c491995c7`. Public identity/gzip requests to entry pages, manifest and changed scripts matched expected decoded bytes (18/18; 8 negotiated gzip).
- WebKit iPhone landscape profile entered solo via the public URL. 4 MSAA samples; 15 shots over a 1,475 ms hold; no increment after release; no page/shader errors. Frame intervals P50/P95 39/87 ms in the short simulated run. This is a functional smoke test, not a 60 FPS, real-device or visual certification.
- Chromium Android landscape profile entered solo: 4 MSAA samples; 16 shots in 1,455 ms; no increment after release, no page/shader errors. Both profiles' numbers are in `experiments/sunbreak-river-v4/qa/cn-aa-release-20261210/public-solo.json`.
- First public PC-host pair attempt timed out before host-ready with the 90-second assertion. On the extended run, host boot was still at village/vegetation after 80 s, then connected. The Android-profile guest opened the host's opponent invite; the guest's scene load remained at stage 5/6 (sky) after 116 s, then displayed `network error`. No two-client live round or authoritative mobile burst observed for this deployment. The last label is not proof that the sky texture itself caused the failure; sky, terrain, actors and equipment load concurrently.
- Personal SeaTalk delivery: the configured owner's DM returned success for both URLs, with solo acceptance instructions and the current 4v4 cold-load limitation. No group broadcast or email.
- Final extended-run browser errors identify a failed guest terrain texture (`./river/assets/afterrain-detail/ganges_river_pebbles/color.jpg`) as well as generic network errors. The page has `<base href="../">`; a separate public GET of its correctly resolved asset URL returned HTTP 200, 1,102,985 bytes with SHA-256 `f5ebfc1d402ff84274004c56e22bab3df4f35437b5f634fc8e1e7762fbd48a34`, matching the manifest. The asset was not omitted; the transport failure's cause is not yet proven.

## Verdict and handoff

Static cutover and both solo browser smokes: PASS. Public cold 4v4 invite-to-live: BLOCKED; not a certification for a dorm tournament. No physical handset or stable 60 FPS claim. No UE/private assets used or changed for this public static cutover; unrelated unfinished private vault was preserved, not published.

Next: capture cold guest request timing and failure codes for mobile terrain, make the optional pebble detail retry/defer without blocking play, then require two independent clients in the same round and confirmed guest hold/release. Separately test roof/foliage shimmer, hostile readability and sustained cadence on physical Xiaomi/iPhone under dorm Wi-Fi.
