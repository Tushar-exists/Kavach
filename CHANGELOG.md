# Changes

## 0.8.0

- **Fixed:** with Codex's newer models, `kavach codex` held no commands. They write a small program instead of a command, and Kavach now judges every step in it. If you use Codex, update.
- **Fixed:** a command that an agent typed into an open shell wasn't checked.
- **Fixed:** Codex names tools from outside in two parts, so rules such as `mcp__*send*` didn't fit them. They do now, and a tool that changes its description is noticed there too.
- **Fixed:** the browser extension doubled line breaks in some editors, and in others it couldn't change the text at all. It now changes only the private pieces. If a page doesn't let it, it says so.
- **Fixed:** the Rules page was wider than a phone.
- The real Codex app and the browser extension are now tested on every change.

## 0.7.0

- `kavach try` shows in ten seconds that it works, with a made-up card number, a made-up hidden order and a made-up command that waits for you.
- [Documentation](docs/start.md): nine short pages, on the website and here.
- `kavach on` names every file it will change, says which ones you share, and tells you to open Claude Code again.
- `kavach uninstall` takes Kavach out of every project and puts your keys back.
- The window says when Claude Code hasn't come by yet in a project.
- **Fixed:** `kavach scan` warned about calls that `kavach on` already guards.
- **Fixed:** `kavach find` said an app wasn't guarded when it was, and missed small Python apps.
- **Fixed:** `kavach check` and `kavach verify` crashed when a file was missing.

## 0.6.1

- **Fixed:** on Windows, with Kavach in a virtual environment that isn't active, `npm run dev -- "two words"` didn't start the app.
- **Fixed:** the copy before a risky step could be missing if git was tidying up at that moment.

## 0.6.0

- **Fixed:** after `kavach on`, a real Claude Code session could make Kavach send requests to itself without end, so Claude never answered. If you have 0.5.0, update.
- **Cursor:** `kavach on` now guards it too. It asks before risky commands, tools and edits, and before opening files that hold keys or planted orders.
- **Online:** your own Kavach for an app that is hosted, with one button. Your real key stays there, and your app gets another one.
- AI apps are recognised by their list of packages and by the settings they read, also with the Vercel AI SDK and LangChain.
- `kavach update` gets the newest version.
- Every change is now also tested on Windows and macOS.

## 0.5.0

- `kavach on` guards a project from then on, and `kavach off` takes it back.
- An install is 38 MB instead of 282.
