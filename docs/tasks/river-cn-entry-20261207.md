# Riverfall: mainland direct entry — 2026-12-07

Objective: serve the pinned public Riverfall single-player and 4v4 clients and their dependencies from `youkongwa.com` in Shanghai. Keep the existing homepage, Mahjong, room store, and GitHub Pages release.

## Tested release

- Public commit `15366f792f29a997bc29b47849d269338b820c85`, game source `2b4abd9fe0d7cebc91c0a050814b93f6be51b5d9`.
- `tools/package-tencent.mjs` verifies every declared asset against the pinned Git blobs and checks the finished archive inventory. Static archive: 236,479,241 bytes, 264 files (160 game, 103 shared, one manifest). SHA-256 `2991efee9c6ae7e4bbae79e3a1ac3948cece832ff121d1937db0eb24afab963b`. `sunbreak/river/public-release.json` SHA-256 `d3f7d9a62c1300185a7426dde286d51426498a1173ba860b7af472135249a076`. Other comparison demos are not in this package.
- The room handler and its Tencent adapter both allow the new exact origin while preserving the old allowlist. `node --test experiments/sunbreak-river-v4/room-service/tencent/acceptance.test.mjs`: 10 passed, 0 failed, including create, join, host start, close and near-miss origin rejection. The two-file service archive checksum is `913a743813ebf44d14007664b8488b254099b92fcd3857a08802404fcc05c7b7`.
- Local staged solo smoke test, with nonlocal browser requests blocked: desktop fullscreen, mouse lock and aim-without-fire passed; emulated touch jump apex 0.78, landed at 0. This is not physical phone or live origin acceptance.
- Sanitized Gateway receipts are in `experiments/sunbreak-river-v4/qa/cn-entry-20261207/`; model identity and billing are provider-reported.

## Production preflight (before activation)

The logged-in Shanghai shell reported healthy nginx and Riverfall services, approximately 25 GiB free, one active vhost reference to the Riverfall snippet and no existing `/sunbreak/` location. Homepage and Mahjong returned 200 (respectively 4,268 and 364,489 bytes). The requested game path returned identical homepage content, not the game. SHA-256 prefixes: homepage and old game fallback `9e514c60c2fa5bd38046`, Mahjong `2f5fd14daca5c4729d2b`. Local relay health OK. HTTPS OPTIONS: new origin 403, legacy Pages 204.

**Checkpoint: staged on Tencent, not publicly activated.** Both archives were uploaded to the instance operator's home outside the served paths. On the instance, `sha256sum -c` returned `OK` for both; tar inventory returned 264 static files and precisely `room-api.mjs` and `tencent/server.mjs` for the relay. No nginx reload, service restart, DB changes or SeaTalk delivery at this checkpoint. Next: confirm the production activation and possible brief room reconnect, then run the scoped cutover and public checks below.

At preflight the read-only count of unexpired game rooms was zero. Recheck before cutover; do not print room IDs, stored state or tokens. Operational review: **do not execute the draft deployment script**. Its nested `types { include /etc/nginx/mime.types; }` is inappropriate for the Ubuntu wrapped MIME file. The Gateway review returned no applicable patch. Inherit the existing MIME map, validate actual module MIME and scoped directory/index handling with nginx, use `/opt/riverfall-rooms/runtime/bin/node`, back up only the required configuration/relay files and retain a rollback path. The review receipts attest to model calls, not script correctness.

## Acceptance gates

1. Stage only the two checked archives privately on the VM, verify their remote SHA-256. Preserve config/service backups outside the public root.
2. Activate only the Riverfall static mount and its existing isolated room service. Check nginx configuration, JS MIME, missing-asset 404, manifest digest and both origin allowlist behaviors. Do not install other software, expose ports, touch the database or change other sites.
3. Verify single-player startup and 4v4 invite → join → manual start → two humans/six AI with desktop and mobile-profile clients, including guest movement/jump. Recheck homepage and Mahjong fingerprints. Verify mainland reachability; distinguish emulation, network probes and physical devices.
4. After successful production checks, send the two Tencent play URLs to the user's SeaTalk DM. Do not distribute an unverified route.

## Production activation — 2026-12-07, Shanghai

The operator approved the cutover. Both archive checksums, the previous service/configuration fingerprints and the zero-unexpired-room check were reconfirmed. Preserved the old two relay files and existing nginx include outside the webroot. The initial activation rolled back when a response-header text check did not recognize a valid 204 response. Both original services were verified healthy. After switching to an exact parsed-header check, the repeat activation passed: HTTPS solo, lobby, JS and manifest matched the pinned release, missing JS returned a real 404, both approved origins received their exact ACAO, a lookalike received 403, and `/` and `/mahjong/` retained their full response hashes. Only Riverfall's service was restarted. No port, DNS, TLS, account or Mahjong change.

- Solo: `https://youkongwa.com/sunbreak/river/`
- Friend lobby: `https://youkongwa.com/sunbreak/river/dorm.html`
- Regional evidence: eight HTTP probes per resource across Guangzhou, Shanghai, Beijing and Chengdu. All returned game HTML or JS as expected, not the homepage. Globalping measurement IDs: solo `23DlV2lnGRISvjXRg00021dnB`, lobby `2lqxtwJz0YSFvejzv00021dnB`, JS `29wd7taQGV30ZWyfc00021dnB`.
- Cold-start transport: 150 precompressed sidecars, decoded and checked against the unmodified source files. 128,625,173 eligible source bytes became 94,125,337 compressed bytes. A public fetch of the 1,273,409-byte presentation engine negotiated gzip (263,033 bytes). Original formats stay available to clients that do not request gzip; direct requests for `.gz` return 404. No change to gameplay, art or baseline asset hashes.
- Before transport tuning, iPhone-profile Playwright WebKit on Windows reached playable solo, with no page errors and `youkongwa.com` as the only game request hostname (83,296 ms in this run). This is an emulator profile, not iPhone hardware or a ten-second cold-start result.
- Android-profile host → desktop guest, two isolated public browser contexts: the invite stayed on the new origin, both sides saw one seat on each team, and the guest waited for manual host start. Both clients entered the same live round; the host's snapshot reported exactly eight slots and two humans. Test room closure was confirmed. There was one transient 429 and no page errors in this run. The slower guest still reported loading at 165 s; four-city availability does not imply quick startup on every device.
- A separate simultaneous cold-start PC-host stress run timed out, including one guest network error. Retain this as a cold-load limitation; do not conflate successful room admission with readiness for play.
- Both public links and the invitation check were sent to the owner's personal SeaTalk DM; the connector acknowledged success. No group broadcast.
- PC-first repeat: desktop public solo reached an active camera with pointer lock. The ready desktop host then invited an Android-profile guest; both connected and entered a live round. Authoritative input evidence: desktop yaw delta 0.96, three shots on intentional hold and three after recapture; mobile displacement 10.43, jump apex 0.818, returned to ground, 19 samples, guest jump forwarded. The strict run still exited nonzero because the host emitted `network error` despite successful gameplay checks. Verdict: mainland deployment and both invitation directions demonstrated; first-load latency and transient network errors remain open. Do not claim hardware, FPS or stability certification.
