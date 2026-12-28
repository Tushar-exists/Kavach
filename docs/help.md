# Something's wrong

Find what you see. If it isn't here, [tell us](https://github.com/Tushar-exists/Kavach/issues), and leave out keys and private data.

## It doesn't install

**"pip" isn't found.** Try `python -m pip install …`, or `python3 -m pip install …` on a Mac. If Python isn't found either, get it from [python.org](https://www.python.org/downloads/).

**"externally-managed-environment".** Your system's Python is locked. Use [pipx](https://pipx.pypa.io) instead, and the same line with `pipx install` in place of `pip install`. To get a newer version later, use `pipx install --force` with the new line.

**"requires a different Python".** Kavach needs 3.11 or newer.

## "kavach" isn't found, or Windows blocks it

Type `python -m kavach` instead of `kavach`. Windows can block small programs it hasn't seen before.

## I can't tell whether it's working

1. `kavach status` lists where it's on.
2. `kavach try` shows you a made-up example.
3. In Claude Code, ask it to run `git push --force` in a test project. Kavach should ask you first.

If Claude Code was open when you ran `kavach on`, close it and open it again. It reads its settings only when it starts.

## Claude Code says it can't connect

Kavach is on for this project but isn't running. Type `kavach` to start it. A new Claude Code session also starts it.

Did you remove Kavach without switching it off? Install it again, run `kavach uninstall`, and then remove it.

## Cursor doesn't run anything any more

The same: Kavach isn't running and can't start. Type `kavach` and read what it says. To carry on without it, run `kavach off` in that project.

## Kavach couldn't start

The file `kavach.log`, in the folder `.kavach` in your home folder, says why.

- **"Something else uses port 8787".** Set `KAVACH_PORT` to a free number for your whole computer, then run `kavach on` again in your projects.
- **"An older Kavach is still running".** Run `kavach stop`.
- **"Your rules were changed outside the Kavach window".** Run `kavach` in a terminal, read what changed, and say whether it was you.

## The window says "Open Kavach from your terminal"

Type `kavach`. It lets in only a window that it opened itself, so that no agent can open one and press Allow.

## "npm run dev" fails for a teammate

`kavach on` changed the `dev` line in `package.json`, and you share that file. They can install Kavach too, or use `npm run dev:unguarded`. If you don't want to share the change, run `kavach off` before you commit.

## It hid something it shouldn't have

Open **Rules** in the window. Under your own app's rules you can choose which kinds of private details are hidden.

## I want it gone

```bash
kavach uninstall
python -m pip uninstall kavach
```

Your rules and the log stay in the folder `.kavach` in your home folder. Delete it if you like.
