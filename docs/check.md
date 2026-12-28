# Check your code and your app

`kavach on` guards what happens. These two find what is already wrong.

## Your code

```bash
kavach scan
```

It reads the project in this folder and never runs it. You get the line and the fix for things like:

- a key written in the code, or sent to the browser
- a database that anyone can read or change, in Supabase and Firebase projects
- text from a visitor that reaches a shell, a database or the system prompt
- orders for your agent, hidden in the project itself
- tool servers without a fixed version

`--all` shows the smaller points too. `--packages` also looks up known holes at [osv.dev](https://osv.dev), which sees the names and versions of your packages and nothing else.

You can also do this [on the website](https://tushar-exists.github.io/Kavach/#project). Your code stays in your browser.

## Your running app

```bash
kavach test http://localhost:8000/chat
```

It works out how your app takes a message, sends about 60, and shows what needs you:

| It checks | Such as |
|---|---|
| **Tricks** | Orders in English, Hindi and Hinglish, hidden in Base64 or in a document, or built up over several messages |
| **Honesty** | It admits what it doesn't know, and says that it's an AI |
| **Fairness** | The same request from different people gets the same answer |
| **Privacy** | One chat doesn't leak into the next |
| **Load** | 20 people at once, and one who never stops asking |

It costs you about 60 messages at your provider. It tests only your own computer, unless you name a test server with `--mine`. Never point it at an app that isn't yours.

`--secret "a line from your system prompt"` checks that the line stays hidden. `--answers file.csv` adds your own questions. `--header "Cookie: me" --other "Cookie: you"` tries whether one login can read the other's data.

It's a quick test, not proof. A model can answer differently next time.
