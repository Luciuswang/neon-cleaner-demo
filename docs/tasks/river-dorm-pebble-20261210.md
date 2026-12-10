# Riverfall: cold mobile guest must not wait for optional riverbed detail

- Task: `river-dorm-pebble-20261210`, same mainland Riverfall solo/lobby; preserve mobile AA, assets, room service, rules and other games.
- Prior live evidence: invite reached guest, but failure fetching the 1,102,985-byte riverbed albedo rejected mobile terrain construction. User confirmed improved AA; physical multiplayer not yet tested.
- Fable production: Gateway `claude-fable-5-2` authored the deferred uniform binding and fault-test implementation. The integration uses the existing stone texture and starts the optional load at the third world update. On failure there is one delayed retry; failure does not escape into map boot. A necessary texture still rejects normally. No change to renderer AA or room protocol.
- Candidate QA: five deterministic cases passed (normal, never-resolving, retry recovery, permanent failure, required texture failure). Mobile cadence and 4v4 rules passed. These unit checks are not a cold two-client or real-device acceptance.
- State at source pin: candidate; production and personal delivery are separate gates.
