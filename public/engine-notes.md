# OSJA — implementation notes

The original `public/py/engine.py` is byte-for-byte identical to the Python file provided for this project. The browser runs it with Pyodide 0.27.7. `bridge.py` adapts selections, snapshots and reconnect checkpoints without translating the combat rules into JavaScript.

`scripts/prepare-engine.py` creates the separately selectable `engine_completed.py`: it fills in the two WIP handlers (including their `(WIP)` names), adds their helper functions. The generated engine is public and inspectable. The default practice and new-room ruleset is Completed; Original is selectable in settings and room creation. No balance changes are applied to existing effects.

Cloudflare Worker endpoints create signed 24-hour room sessions and sign short-lived Ably TokenRequests. Browser credentials are limited to the room channel and a private receive channel. A guest cannot request host permissions or subscribe to another guest’s private snapshot channel. The API key is supplied as the `ABLY_API_KEY` Worker variable from wrangler.jsonc, never in the browser bundle.

The first authenticated guest is bound by the host. Commands validate the Ably client identity, ownership, stage and engine availability. Requests are serialized and deduplicated. Bid amounts and unplayed abilities are omitted from the other player’s snapshot. The host persists a whitelisted JSON object graph after completed actions in sessionStorage; identity-sensitive ability constants and shared references survive restoration. Pending actions roll back to the last completed checkpoint after a host reload. Opening the host in another device does not transfer its checkpoint. Live matches require the host browser to remain open; the engine is peer-hosted, not server-authoritative.

## Standalone Cloudflare deployment

See the README in the ZIP. Your supplied key is included in wrangler.jsonc as requested. Install Node 24+, run `npx wrangler login`, then `npm run deploy`. No Python installation is needed for deployment. Cloudflare serves the same Worker bundle; no database is required.

The host browser runs the original Python game. Keep its tab open. Browser sessions and checkpoints do not transfer to another device. This is friendly peer-hosted play, not a server-authoritative tournament system.

## Original behavior to keep in mind

The rules page documents retained source quirks: cumulative Finales Ritual damage, combined multi-hit damage, background-copy type changes, maximum-health changes, first-calculation consumption of damage boosts, the fixed-damage No damage exception, and the original five-step priority schedule. Failed actions are restored rather than silently replaced with a different combat outcome.
