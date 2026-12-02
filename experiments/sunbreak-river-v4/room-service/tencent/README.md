# Riverfall rooms on the Tencent VM (candidate)

Status: written but NOT executed by the author. Run acceptance.test.mjs before any use. The test assumes `start` is `{op,room,token}` and `sync` is `{op,room,token,seq}`, that the host cannot start alone, and that re-join with the same token returns the same member; adjust the test if room-api.mjs differs. Nothing here installs, enables, exposes, buys or changes firewall rules. Do not touch Mahjong or any other service.

## Layout
- /opt/riverfall-rooms/runtime/bin/node: private Node 24 (not the system or Mahjong node).
- /opt/riverfall-rooms/room-service/{room-api.mjs,0000_aberrant_red_wolf.sql,tencent/}.
- Data: /var/lib/riverfall-rooms/rooms.sqlite (StateDirectory, 0700, user riverfall-rooms).
- Listens on 127.0.0.1:8786 only (RIVER_PORT, 1024-65535).

## Read-only preflight
- `ss -ltnp | grep 8786` shows nothing (port free).
- `systemctl list-units --type=service` : note existing services; none are to be edited. Record the Mahjong service status (`systemctl status` on its unit, plus its listening port in `ss -ltnp`) BEFORE any Riverfall step and again AFTER start, proxy reload and rollback; the two must be identical (same PID, active state and port).
- `/opt/riverfall-rooms/runtime/bin/node --version` is v24.
- `id riverfall-rooms`, `df -h /var/lib`, `systemd-analyze verify riverfall-rooms.service`.
- `nginx -T` (or your proxy equivalent) read only, to find the server block for the API hostname.

## Test, then operator-run start
- `/opt/riverfall-rooms/runtime/bin/node --test acceptance.test.mjs` (temp dir and random loopback port only).
- Dedicated system user, unit copy, `systemctl start riverfall-rooms` are manual, reviewed steps. Never set RIVER_LOCAL_QA in the unit.
- `curl http://127.0.0.1:8786/healthz` returns `{ok:true}`.

## HTTPS proxy (separate reviewed change, only the Riverfall location)
```
location = /api/room {
  proxy_pass http://127.0.0.1:8786;   # no URI part: path forwarded unchanged
  access_log off;                      # bodies carry tokens; do not log
  client_max_body_size 16k;
  proxy_read_timeout 15s;
}
```
Do not map /healthz or any other path. Do not log request bodies. Run `nginx -t` before reload. TLS: `openssl s_client -connect HOST:443 -servername HOST -verify_hostname HOST -verify_return_error` must verify the chain, hostname and expiry; then `curl -i -X OPTIONS -H 'Origin: https://luciuswang.github.io' https://HOST/api/room`.

## QA matrix
| Case | Expect |
|---|---|
| Origin https://luciuswang.github.io | allowed, exact ACAO, never `*` |
| other, missing or localhost Origin | 403, no ACAO |
| RIVER_LOCAL_QA=1 (manual local run only) | exactly http://localhost:5190 and http://127.0.0.1:5190 allowed; any other local port or scheme 403 |
| create / join | member 0 / 1 |
| host start alone, guest start | rejected |
| host start with 2, guest sync with seq 1 then 2 (>=1, strictly increasing, more than 80ms apart) | 200 |
| page refresh (same token), restart | same member, room kept |
| body over 16KiB, fixed or chunked | 413 |
| other paths, GET /api/room | 404, 405 |

## Rollback (Riverfall only)
`systemctl stop riverfall-rooms`; remove only the `location = /api/room` block and reload the proxy after `nginx -t`; remove only the riverfall-rooms unit. Keep /var/lib/riverfall-rooms unless deletion is explicitly decided. Touch no other unit, port, vhost or firewall rule.
