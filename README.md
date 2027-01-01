# medicgames.thealifbata.com

Game server for TheAlifBaTa tactical and combat-medic browser games.

- `bundle.tar.gz` contains `server/` and `public/` (unpacked by the Dockerfile)
- `public/` static site: portal page plus each game in `public/games/<slug>/`
- `public/shim.js` stands in for the Claude artifact runtime (room relay, leaderboard, user id), so the same game files run on this domain
- `server/server.js` Node 22, no npm dependencies: static files, WebSocket room relay at `/ws`, leaderboard API at `/api/scores`, health check at `/healthz`
- `two-medics.tar.gz`: Two Medics, 3D airway, IV and IO trainer for one or two players
- Scores are stored in `/data/scores.json`; mount `/data` as a persistent volume

## Deploy (Coolify)
1. New resource → Public repository → this repo, branch `main`, build pack **Dockerfile**
2. Port 3000, domain `https://medicgames.thealifbata.com`
3. Persistent storage: volume mounted at `/data`
4. Cloudflare DNS: `A medicgames → VPS IP`, proxied; WebSockets are on by default

## Local run
`node server/server.js` then open http://localhost:3000

## Limits
16 players per room, 300 rooms, 64 KB per message, 80 messages per second per client.
