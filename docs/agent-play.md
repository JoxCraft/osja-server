# Playing OSJA against ChatGPT
Open a regular room in your usual browser. In ChatGPT Desktop's built-in browser, open a **separate guest tab** at `https://osja-server.pages.dev/?room=YOURCODE&agent=1`. Enable Site tools under Settings > Browser > Permissions if needed. Use ChatGPT Work or Codex with a model that supports Site tools and ask it to join as ChatGPT and play the duel, using the OSJA tools.

The agent page reuses the normal authenticated guest session and normal multiplayer actions. It receives the existing viewer-1 snapshot only, including hidden information belonging to the guest, never the host engine or unrevealed enemy loadout. Tool registration is opt-in via the agent URL and only occurs in a supporting browser. Normal room URLs, rules, networking and player UI are unchanged.

The tools expose the catalog, room join, board, loadout, bid, priority flags, casting, target selection, passing, draw, resignation and rematch. Every target prompt is identified by its choice ID and numbered options. An action can remain pending while the host responds or chooses a target; poll the board rather than recasting it. Only use IDs from the latest board. Keep both tabs open. Agent-originated RPCs have a longer timeout so the agent can choose targets.

WebMCP support: https://help.openai.com/en/articles/20001423-using-site-tools-in-the-chatgpt-desktop-app

A custom MCP plugin is not required for this desktop workflow. The tools are only available while the agent page is open and the selected ChatGPT model/surface supports site tools.
