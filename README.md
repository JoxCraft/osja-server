# OSJA — Cloudflare edition

A complete, self-hostable two-player game with a dark arena, custom illustrated ability cards, private room codes, loadout building, health bidding, reaction targeting, a practice opponent and an in-game rules guide.

## Deploy from GitHub

In Cloudflare, create a Worker and connect this repository. Use these build settings:

| Setting | Value |
| --- | --- |
| Repository | `JoxCraft/osja-server` |
| Production branch | `main` |
| Worker name | `osja-duel-arena` |
| Root directory | Repository root |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` |

The Worker name must match `name` in `wrangler.jsonc`. Cloudflare builds the generated Worker from source, so no prebuilt `dist` folder needs to be committed. If your current Cloudflare project is Pages, create a Worker connected to this repository to run the room authentication endpoints.

## Deploy from your computer

Install **Node.js 24+**, download or clone this repository, and open a terminal inside its folder.

```sh
npx wrangler login
npm run deploy
```

Wrangler may ask to install its command-line package on first use. Follow its Cloudflare login prompt. Deployment builds the game automatically and prints your `workers.dev` URL. Open that URL and select **Play with a friend**. Create a room and send the code or invite link to the other player.

**Your supplied Ably key is already included in `wrangler.jsonc`, under `vars.ABLY_API_KEY`, as you requested.** It is passed to the Cloudflare Worker. Change that one value if you want to use another Ably key. No separate secret setup is required, and the browser receives short-lived room credentials.

Deploy this package as a **Cloudflare Worker**. The Worker serves the website and its `/api/room` and `/api/token` endpoints. No database or paid hosting integration is required by the code. Your own Cloudflare and Ably account limits still apply.

## Play

1. Both players choose 4 core abilities privately. Verführerisches Angebot allows 6 but starts you at 400 health; Immer vorbereitet adds 3 skirmishes.
2. Both players bid health in multiples of 5. Both bids are paid. The higher bidder starts; ties are random. Each player keeps at least 200 health.
3. Use your own main phase for normal abilities. Turn on reaction windows to answer opposing abilities with Fast abilities. Extra abilities do not use your normal slot.
4. The stack resolves newest first. Reduce the opposing player to zero health to win.

The host browser runs the original Python engine using Pyodide. **Keep the host tab open during the match.** Reopening the same tab restores its room session and last completed checkpoint. The host can inspect game memory, so rooms are intended for friendly play rather than trusted tournaments.

The **Rules** tab explains timing slots, damage, keywords, all 10 secrets, monsters and the original source quirks. Ability cards retain their original German names and include English summaries; inspecting a card also shows its original German text.

## Original and Completed rules

- **Original:** executes the submitted Python engine unchanged, including its quirks and unfinished abilities.
- **Completed:** changes only the two unfinished handlers: Zellteilung and Schuss und Schlag. All existing resolved ability effects and timings are preserved. The new copy-reset and overkill policies are explained in the Rules tab.

The host chooses the ruleset when creating a room. Completed is the default. Original practice is available through settings.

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

The test suite has 28 checks covering original engine identity, existing effects, counter timing, damage modifiers, both finished abilities, hidden snapshots, checkpoint identity, request signing and guest permissions. Browser testing also covered practice attacks, target selection and counter resolution. A live two-player match has not been browser-verified on your own Cloudflare account.

You can optionally run `node scripts/check-ably.mjs` to verify that the configured key can issue room credentials.

## Files

- `public/`: browser UI, illustrations, rules and Python engine.
- `worker/index.js`: Cloudflare routes and Ably authentication.
- `wrangler.jsonc`: your Worker name and Ably configuration.
- `scripts/build.mjs`: packages all assets into one deployable Worker module.
- `dist/server/index.js`: generated Worker, created automatically when building or deploying.
- `tests/`: rule and Worker checks.

This repository contains no ChatGPT Site identity or repository credentials. It does not depend on the previously hosted preview, and your Ably key has been removed from that preview’s active configuration.
