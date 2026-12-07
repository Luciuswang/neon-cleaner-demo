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
