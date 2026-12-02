# Riverfall friend rooms — existing Tencent VM candidate

Status: local candidate, not a playable public release. The owner authorized use of the existing Mahjong VM, not changing Mahjong or buying/expanding any service. Pages stays unchanged pending remote verification.

The portable room handler now has a separate Node 24 + SQLite host, systemd unit, exact-path TLS proxy notes and executable acceptance tests in `experiments/sunbreak-river-v4/room-service/tencent/`. Use an independent runtime, account and database rather than the Mahjong runtime, deployment hook or data. The server connects room members; the host browser still simulates play.

The initial mobile-profile host/desktop guest case reproduced a guest-side “server error (200)” after membership was already recorded. The client now distinguishes an unreadable or timed-out response body from HTTP status, allows a longer initial handshake and retries joining with the same identity; ambiguous room creation is not repeated. The cause of the original unreadable body was not independently measured.

Evidence: `experiments/sunbreak-river-v4/qa/tencent-room-20261202/`. Both local host directions passed with separate Chromium contexts, a landscape mobile profile and WebRTC blocked: guest opens invitation only, sees the same room, chooses a team, host explicitly starts and both see six AI. The Node service acceptance run reported eight passes including the parent test; existing gameplay rules regression passed. These are not physical-iPhone, cellular, public HTTPS, guest motion or app-switch acceptance. Sanitized Gateway receipts contain requested/returned `claude-fable-5-2`, reported cost/usage (not independent upstream billing). QA review amendments were applied before final tests.

Public release gate: BLOCKED. The pinned SSH host answered but did not authenticate this workstation's non-interactive key login. The task browser opened Tencent's official login page. No passwords tried, no VM, firewall, Mahjong webhook or service changes, and no public Pages release. Private UE vault restore reported preserved local changes; this web-only slice touched no private assets.

After owner sign-in: read-only survey of headroom, existing Mahjong health, trusted HTTPS and proxy; deploy only the isolated room endpoint with rollback, verify Mahjong health before/after. Validate public invites in both host directions, team choice, host start, guest movement and app-switch/rejoin; only then publish configured Pages frontend and send the playable links to the owner's personal SeaTalk.
