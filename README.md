# OSJA — Cloudflare edition

A complete, self-hostable two-player game with a dark arena, custom illustrated ability cards, private room codes, loadout building, health bidding, reaction targeting, a practice opponent and an in-game rules guide.

## Your existing Cloudflare Pages site

This repository is connected to the Cloudflare Pages project `osja-server`. Pushing `main` deploys the complete game to that existing project. Keep the output directory at the repository root. The committed `_worker.js` serves the interface and the room authentication endpoints, so the existing buildless Pages setup can continue to work.

After changing source files or the Ably key, run `npm run build` and commit the regenerated `_worker.js` along with your changes. The supplied key is used by this server entry point; a Cloudflare `ABLY_API_KEY` environment variable can override it. The game browser receives only room-scoped tokens.

## Optional separate Cloudflare Worker

In Cloudflare, create a Worker and connect this repository. Use these build settings:

| Setting | Value |
| --- | --- |
| Repository | `JoxCraft/osja-server` |
| Production branch | `main` |
| Worker name | `osja-duel-arena` |
| Root directory | Repository root |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` |

The Worker name must match `name` in `wrangler.jsonc`. Cloudflare builds the generated Worker from source, so no prebuilt `dist` folder needs to be committed. The existing Pages deployment also supports the room endpoints through `_worker.js`.

## Deploy from your computer

Install **Node.js 24+**, download or clone this repository, and open a terminal inside its folder.

```sh
npx wrangler login
npm run deploy
```

Wrangler may ask to install its command-line package on first use. Follow its Cloudflare login prompt. Deployment builds the game automatically and prints your `workers.dev` URL. Open that URL and select **Play with a friend**. Create a room and send the code or invite link to the other player.

**Your supplied Ably key is already included in `wrangler.jsonc`, under `vars.ABLY_API_KEY`, as you requested.** It is passed to the Cloudflare Worker. Change that one value if you want to use another Ably key. No separate secret setup is required, and the browser receives short-lived room credentials.

Both the existing **Cloudflare Pages** deployment and a standalone **Cloudflare Worker** serve the website and its `/api/room` and `/api/token` endpoints. No database or paid hosting integration is required by the code. Your own Cloudflare and Ably account limits still apply.

## Play

1. Both players choose 4 core abilities privately. Verführerisches Angebot allows 6 but starts you at 400 health; Immer vorbereitet adds 3 skirmishes.
2. Both players bid health in multiples of 5. Both bids are paid. The higher bidder starts; ties are random. Each player keeps at least 200 health.
3. Use your own main phase for normal abilities. Turn on reaction windows to answer opposing abilities with Fast abilities. Extra abilities do not use your normal slot.
4. The stack resolves newest first. Reduce the opposing player to zero health to win.

The host browser runs the original Python engine using Pyodide. **Keep the host tab open during the match.** Reopening the same tab restores its room session and last completed checkpoint. The host can inspect game memory, so rooms are intended for friendly play rather than trusted tournaments.

The **Rules** tab explains timing slots, damage, keywords, all 10 secrets, monsters and the original source quirks. Ability cards retain their original German names and include English summaries; inspecting a card also shows its original German text.

## Play against ChatGPT

1. Create a private room in your usual browser and keep the host tab open.
2. In Work or Codex in the ChatGPT desktop app, open the built-in browser in a separate guest tab and visit the room invite with `&chat=1` appended. An invite ending in `?room=ABCD2345` becomes `?room=ABCD2345&chat=1`.
3. Check **Site tools** in the built-in browser, then ask ChatGPT to use the OSJA tools to join as your opponent, choose its own loadout, and play its turns.

This requires a ChatGPT desktop account with [Site tools](https://help.openai.com/en/articles/20001423-using-site-tools-in-the-chatgpt-desktop-app). The tools act from the guest seat and show the same information as a human guest. Keep both tabs open. If a conversation turn ends while the match is waiting on a move, ask ChatGPT to continue.

## Practice against the bot

Select **Play vs. bot** and choose your loadout and opening bid. Completed practice starts with 16 curated loadouts, including early Fast finishers, Gelbe Karte, teaching, sacrifice, secret recycling, and multi-hit damage. The bot samples a random opening loadout on a fresh profile and rotates loadouts on rematches. It searches actual game positions for replies, including early attacks against dangerous monsters or passing to keep an attack slot open, and uses revealed cards to estimate what the opponent can play next.

The bot weighs the HP cost of a bid against the estimated value of going first. It learns from revealed bids, abilities, and match results to adjust its bids and try variants of its own loadouts. Practice and its history stay in this browser, with separate histories for Original and Completed.

## Original and Completed rules

- **Original:** executes the submitted Python engine unchanged, including its quirks and unfinished abilities.
- **Completed:** implements Zellteilung and Schuss und Schlag, includes rule fixes, gives Lebender Schild **Super 2**, and makes Hartes Training grant **20 Wut**. Lebender Schild uses the same cooldown rules as the other Super abilities and cannot be taught with Lebenslehre or selected for Alles oder nichts.

The host chooses the ruleset when creating a room. Completed is the default. To practice under Original rules, visit `/?practice=original`.

## Local development

```sh
npm run dev
```

This runs the Worker locally with Wrangler, including room authentication and the configured Ably key. For a lightweight static preview without online rooms, use `npm run preview`.

## Edit and test

```sh
npm run build
npm run validate
```

The deployment build needs only Node; the generated Completed engine and ability catalogue are already included. To change the original Python definitions and regenerate those outputs, install Python 3.12+ and run:

```sh
npm run generate:engine
npm test
```

The test suite covers original engine identity, existing effects, counter timing, damage modifiers, both finished abilities, hidden snapshots, checkpoint identity, request signing, guest permissions and the Pages deployment adapter. Browser testing also covered practice attacks, target selection and counter resolution.

You can optionally run `node scripts/check-ably.mjs` to verify that the configured key can issue room credentials.

## Files

- `public/`: browser UI, illustrations, rules and Python engine.
- `worker/index.js`: Cloudflare routes and Ably authentication.
- `_worker.js`: generated and committed entry point for the existing Cloudflare Pages site.
- `_routes.json`: routes the game and API through the Pages entry point.
- `wrangler.jsonc`: your Worker name and Ably configuration.
- `scripts/build.mjs`: packages all assets into one deployable Worker module.
- `dist/server/index.js`: generated Worker, created automatically when building or deploying.
- `tests/`: rule and Worker checks.

This repository contains no ChatGPT Site identity or repository credentials. It does not depend on the previously hosted preview, and your Ably key has been removed from that preview’s active configuration.

### Turn clock
Each player has 120 seconds of decision time per displayed turn (including all reactions and phases). Three hourglasses per match automatically refill the clock. After the final refill expires, the host automatically passes that player's priority windows until the next turn. The timer pauses during engine processing and disconnection; already resolving automatic effects still complete.
