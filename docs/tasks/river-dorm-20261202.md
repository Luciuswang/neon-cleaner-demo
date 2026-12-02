# Riverfall dorm invitations

Task `river-dorm-20261202` • owner: web integration • 2026-12-02.

## Objective and scope

Open a private friend room before the 3D scene loads. The host can select a locally generated team/opponent QR or link, guests can choose a side, and only the host starts. This is an independent Pages entry, not a replacement for the domain homepage. Unchanged: existing solo and direct invites, quick match, Tencent database/service, UE assets, match rules. A same-room post-match rematch is not included.

## Implementation / write set

Gateway `claude-fable-5-2` generated the plan, gate review, standalone shell, iframe wiring, package list, integration revisions and QA. The shell keeps one anonymous cloud session, with a single-use same-origin frame bridge; only the short room ID and side intent travel in the shared URL. Vendor: qrcode-generator 2.0.4, MIT notice in the public bundle. Source and evidence are confined to the Riverfall experiment plus this task and the normal sync records. The prior private UE vault remains untouched: its restore encountered pre-existing uncommitted changes.

## Verification and decision

Evidence in `experiments/sunbreak-river-v4/qa/dorm-20261202/`. Real local room service, independent Chromium contexts, PC and mobile-profile hosts: both QR variants independently decoded to the same room with different side preferences, correct admission and changes of team, manual start, distinct seats, two humans and six bots. PC-host run also checked the duplicate-tab lock and refused a second bridge attachment. Local service tests 8/8 and the match-rules regression passed; packaging verified 153 local files and 103 shared dependencies.

The first software-renderer QA did not demonstrate guest switching. The final runs used the installed browser's normal renderer and independently verified both map handoffs before the switch assertion. No private-room link or credential in evidence. QR decoding is not a physical phone camera test; touch-profile Chromium is not iOS/SeaTalk, and two clients are not eight physical devices. Model/usage receipts are Gateway-reported.

**Decision: CONDITIONAL PASS** for the opt-in candidate. Next: verify the uploaded bytes and both invitation directions against the public Tencent endpoint, then share the live playable entries.

**Public release: PASS for scoped browser tests.** PR 28 landed in `2f8e81442c999fb3a338efdc9f295007456e669d`; four public entry/QR/bridge files matched the source byte for byte. Both untouched public URLs and the real room API were used: one desktop host and one mobile-profile host, each with a separate guest. Both link choices decoded, guests selected or changed sides, and neither game started until the host requested it. Both clients then entered warmup with different seats and 2 humans + 6 bots. The PC run also rejected duplicate membership in a second same-browser tab and a replayed iframe handoff. Diagnostics recorded no page errors in these runs. Public room-link generation after the click was 91/150 ms; both maps becoming ready after guest admission took roughly 52/53 seconds in this particular test. This is not a campus-network benchmark. Next field check: real iPhone SeaTalk app switching and physical camera scan with a dorm group.

The owner’s personal SeaTalk DM acknowledged successful delivery of the public dorm and solo links. The domain homepage, Mahjong deployment and prior demo URLs were not replaced.
