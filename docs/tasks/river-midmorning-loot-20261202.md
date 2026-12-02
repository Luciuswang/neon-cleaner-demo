# Riverfall | 10:30 morning, grounded meadow, sleeve, field gear

Scope: only the Riverfall web map and its isolated room handler. Other maps, room layout, damage/cadence, private UE assets and Mahjong remain unchanged.

Desktop and mobile share the warmer 49-degree sun direction and cool shaded-side lights. The mobile sky was rebaked. Root colours transition to a darker soil tone, and curled Bermuda, broad/leafy and ribbon cover layers were removed from the active dressing. The sleeve has a smoother forearm-to-cuff transition and rotation blending in the reload rig; no source actor model replacement.

A defeated opponent now drops a folded vest pouch. Walk over it to refill temporary armour to 25; it does not stack or enter a profile. Solo and the authoritative local 4v4 simulation clear all armour at end/reset; only opponents collect in squads. The HTTPS relay validates bounded live snapshot fields. An updated client will keep loot disabled in a cloud room if its authenticated relay does not advertise support; older rooms stay playable and the host does not get a private armour advantage.

Pre-publication verdict: local gameplay PASS; sampled visuals CONDITIONALLY PASS, not a continuous-art or physical-iPhone certification. Evidence: `experiments/sunbreak-river-v4/qa/midmorning-20261202/`. Checks cover offscreen desktop/mobile WebGL, six sampled arm poses per profile, solo pickup/HUD/absorption/reset, deterministic public simulation including enemy-only/one-shot pickup, 4v4 regression, fresh local server/guest snapshot round-trip and clear, nine service test results. Independent Gateway review identified a mobile history-restore pouch renderer lifecycle issue; the correction preserves the renderer on persisted pagehide and recreates it if necessary. Gateway-reported model and usage in the evidence folder; no independent upstream billing assertion.

Release gates: exact-commit Pages bundle and CDN comparison, live desktop/mobile open and two-client lobby check; Tencent handler rollout separately gated by safe operating access and verification. No player equipment inventory, extraction or cross-match storage.
