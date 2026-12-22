# Changelog

This file records notable changes to Hachi.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).
Until 1.0, a minor version can include breaking changes.

## 0.3.0 - 2026-12-22

### Added

- The installers show one progress line with the download percentage and size, and print the full output only when a step fails.
- The first `hachi` on a terminal runs the guided setup when no provider is set up.
- GitHub and GitLab integrations read repositories, files, and pull or merge requests.
  GitHub also has write tools, and each one asks for approval first.
  `docs/guides/github-integration.md` explains the setup.
- Bundled skills look up package details for Go modules, Hex, and RubyGems.
- A request to wake a run goes through a durable job queue, so it survives a restart.
- The web UI has provider logos and its own favicon.

### Changed

- `hachi quickstart` shows one step at a time on its own screen and asks only for a provider and a key.
  Guided access and no spending limit are the starting values, and you can change both on the last screen before your settings are saved.
- The key prompt in `hachi quickstart` shows a dot for each character and a count, so you can tell that a paste arrived.
- `hachi serve` prints one short line for each message, tool, and error, and writes the full log to `gateway.log`.
  It also says where the access token is saved instead of printing the token.
- An MCP server that the agent adds starts only in the unrestricted tier or after you allow it in `[mcp_servers] allowed_servers`.
- A saved key is used only for its own provider and address.
  If you use a custom endpoint with a key saved by 0.2.3, enter the key again with `hachi quickstart`.
- An installed Ollama no longer replaces the recommended provider as the preselected choice.

### Fixed

- Choosing no spending limit in `hachi quickstart` removes a limit saved earlier.
- Hachi no longer reports every bundled skill as a node ID collision when a session starts.
- Skills that Hachi learns are saved in your skills folder instead of the installed package, where an upgrade removed them.
- A key that setup saved in the system keyring works after you close the terminal you ran setup in.
- Ctrl+C stops `hachi serve` and `hachi gateway` at once on Windows, instead of after up to a minute.
- Switching provider in setup no longer keeps the old provider's key name and server address, which could send its key to the new server.
- Changing a provider's address in the web settings asks for its key again instead of sending the saved key to the new server.
- Setup prompts no longer end with an empty `()`.
- Gemini tool calls keep the data that Gemini needs on the next turn.
- A model id such as `openai/gpt-4o-mini` stays on the gateway you configured, such as OpenRouter.
- The agent stops when it repeats the same tool call or a tool runs too long, and a sub-agent that times out no longer holds up its caller.
- Memory writes that happen at the same time no longer overwrite each other, and a failed edit keeps the saved fact.
- Restoring a backup removes leftover SQLite files that could bring back old data.
- Recovering the job queue no longer releases jobs that are still running.
- File uploads are no longer held in memory twice, and an interrupted upload leaves nothing behind.
- The session store opens again right after a crash on Windows.
- The preview of `hachi session clean` counts every session it would remove.

### Security

- Sessions keep their owner across restarts, and reading a session's messages checks the owner.
- `browser_screenshot`, terminal commands, file downloads, and blob storage follow the allowed and blocked paths.
- Skill packs can no longer write or delete files outside their own folder through a crafted name, path, or link.
- Invalid gateway limits and timeouts fall back to safe values instead of blocking the server.

### Fixed

- The first-run key prompt offers every provider that `hachi quickstart` does except a custom endpoint, and points to `hachi quickstart` for the rest.
- Switching provider from the first-run key prompt configures the provider you pick, even when the environment holds a key for another one.
- Switching provider from the first-run key prompt drops the previous provider's endpoint, headers, and key reference, so the new key can't go to the old endpoint.

## 0.2.3 - 2026-12-17

### Fixed

- The gateway app factory fails closed when no auth token is configured, and tests and OpenAPI export opt in explicitly.
- Provider settings allow switching the provider kind and model after onboarding, including Gemini models.
- Search fallback status reports Tavily when it is active instead of always reporting the Playwright fallback.
- Authoring keeps space below the `.og` explainer banner and wraps long source error text on phones.
- Settings buttons show their hover and active states again.
- The Dictate menu names Hachi instead of speaking as "I".
- TypeScript build info files are ignored by Git.

## 0.2.2 - 2026-12-13

### Added

- `hachi upgrade` upgrades the installed package with the manager that installed it: `uv`, `pipx`, or `pip`.

## 0.2.1 - 2026-12-13

### Added

- Windows subprocess execution uses Job Objects to contain child processes and clean them up on exit.
- The ObjectGraph tree groups nodes by kind.

### Fixed

- The PowerShell installer handles native command stderr, forces `uv tool install`, and locates the installed launcher directly on disk instead of falling back to a source clone.
- Prompt routing errors surface clear messages and headers, and the web UI recovers from gateway auth failures during prompts.
- TUI chat send and streaming work reliably end to end.
- Memory fact round-trips stay isolated across layers and sessions.
- Subprocess containment, HTTP exception responses, Telegram allowlist enforcement, REST secret HTTPS checks, and Windows occupied-port detection behave consistently.
- Web UI polish across the Home, Conversation, Review, Authoring, Spend, and ObjectGraph screens, including pending attachments, hover states, keyboard navigation, and legend wrapping.

## 0.2.0 - 2026-12-08

### Added

- The published wheel bundles the built web UI at `hachi/webui/dist`, so `hachi serve` works from a PyPI install without Node or a source checkout.
- `hachi serve --open` opens the web UI in your browser once the gateway answers readiness, and the guided setup hands off to it.
- `hachi serve` hands the gateway bearer token to the web UI in the URL fragment, and the page keeps it in `sessionStorage` for the tab and removes it from the address bar, so the UI can call protected routes without a proxy injecting the header.
- The web UI calls the gateway through the `/api` prefix under `hachi serve`: the gateway strips it in-process, as the Vite dev and nginx proxies do.
- `HACHI_NO_BROWSER=1` keeps the browser closed: `hachi serve --open` and the quickstart hand-off print the URL and keep serving.
- On the `sqlite` and `fts5_only` memory backends, the Memory screen lists the user profile, Hachi's directives, and the workspace facts from the memory files.
- On the `sqlite` and `fts5_only` memory backends, the user profile tools, `/remember`, and the memory API save to and delete from `profile.og`, `agent.og`, and the other memory files, with a limit of 25 facts per profile.
- On the `sqlite` and `fts5_only` memory backends, each turn starts with the user's profile, the agent's directives, and the newest facts from the memory files.
- A `sqlite` memory backend, the default, that keeps vectors with `sqlite-vec` next to the keyword index over the `.og` memory files.
- A memory recall benchmark (`uv run python -m benchmarks.memory_bench`) that scores each memory backend on 60 facts and 45 queries.
- A writing style guide in `docs/style-guide.md`, checked on every commit and in CI, where a finding now blocks the change.
- `pre-commit` hooks for writing style, commit messages, and ruff.
- Pull request checks for the title, the description, a linked issue, and commit messages.
- A policy for AI-assisted contributions in `CONTRIBUTING.md`.
- CI scans every tracked file for committed credentials and fails the build on a match.
- A docstring layout check (Google style) for files a change touches under `src/`.
- `scripts/check_standard.py` checks each change against the code standard's ratchet (size, complexity, added ruff rules, environment reads, and strict typing) in pre-commit, preflight, and CI.
- CI runs the Python test suite again, on Linux, with a coverage floor, and runs the frontend tests.
- Biome lints and formats the web UI, and `scripts/check_standard.py` fails on new frontend lint findings.
- `read_env` in `hachi.core.config` for reading one environment variable outside the settings models.
- A code standard in `docs/engineering/` for structure, Python, TypeScript, the gateway API, and tests, with ADRs that lock the tech stack, keep the engine synchronous, and version the gateway API.

### Changed

- The last step of `hachi quickstart` offers "Open web UI" first and defaults to it when a build exists.
  With no build it offers "Start Hachi TUI now" first, so a new install never points the browser at a URL that serves nothing.
- Semantic memory runs on SQLite: `memory.backend` defaults to `sqlite`, which needs the `memory` extra (`pip install 'hachi-og[memory]'`, or `uv sync --extra memory`).
  Without it, Hachi uses keyword search over the `.og` memory files, and `hachi doctor` says so.
  A settings file that still names `chroma` reads as `sqlite`.
- Skills are ranked by keyword search only.
- `CODEOWNERS` lists owners by area (core, the `.og` engine, the gateway, the web UI, CI and tooling, and the standard), so assigning an area is a one-line change.
- The session start hook reminds coding agents of the code standard and the command that checks it.
- `AGENTS.md` is now the main rules file for coding agents, and `CLAUDE.md` imports it.
- The architecture overview moved from `ARCHITECTURE.md` to `docs/architecture/README.md`.
- The code of conduct is now Contributor Covenant 3.0.
- The root docs were rewritten to follow the style guide, and claims were checked against the code.

### Fixed

- `hachi serve` waits for the gateway to answer readiness with a configurable 30 second budget, and reports an occupied port as its own error instead of a five second timeout.
- Under `hachi serve`, every call the web UI made to `/api/<route>` answers from the gateway instead of 404, and a missing API route answers 404 instead of the web app.
- The TUI opens on the chat with a focused composer and starter prompts at 80x24, instead of a dashboard with no text box and a demo transcript.
- Pasting an API key in `hachi quickstart` no longer waits on a locked macOS Keychain: the key is checked with the provider first, the keychain write is bounded, a store that does not answer falls back to the `0600` `config_dir/.env` file, and `HACHI_SECRET_STORE=dotenv` skips the keychain entirely.
- Without the `memory` extra, `/remember` and `POST /memory/facts` save to the memory files, `/remember` says so when a save fails, and the recall endpoint searches the memory files.
- `hachi backup` and `hachi restore` cover the memory files and the memory records; before, a backup held no long-term memory on the default backend.
- Without the `memory` extra, Hachi saves facts from conversations to the `.og` memory files and recalls them in later turns; before, it did neither.
- Without the `memory` extra, keyword memory search finds facts for natural questions; recall at 1 on the memory benchmark rose from 0.29 to 0.71.
- Validating a routing change (`POST /config/routing/validate`) reports when a capability is routed to a much pricier model than the default.
- Waking a durable run no longer logs a job queue failure on every call.
- The strict mypy gate checks types across Hachi's own modules; before, it read every `hachi` import as untyped.
- On Python 3.11, the setup wizard's arrow-key menu works instead of falling back to the numbered prompt, and the terminal is restored afterward.
- `hachi skill new` prints the created path on one line, so it can be copied.
- QA report file names keep the timezone of the time they were generated for.
- Garbled text in the TUI's schedule rows and the web UI's voice settings panel.
- Empty values now show the same marker in the CLI, the TUI, and the web UI.
- On Windows, unknown API paths return 404 instead of the web app.
- On Windows, the test suite no longer writes to an installed Hachi's settings, permissions, sessions, or memory.
- Recent jobs and interactions list newest first even when their timestamps are equal.

### Removed

- ChromaDB (ADR-0010): the `chroma` memory backend and its vault, the `memory.graph`, `memory.core_memory_max_entries`, and `memory.decay_half_life_days` settings, and the `chromadb` package.
  Facts in a ChromaDB vault aren't copied to the memory files.
- The `search_attachments` tool and its index.
- Internal audit, strategy, and planning documents.
- The old `TOKOBOROS_*` environment variables are no longer read.
  Rename any you still set to their `HACHI_*` names, such as `HACHI_SMTP_USER`.
