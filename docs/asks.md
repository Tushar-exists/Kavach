# When Kavach asks you

Your agent stops, a page opens in your browser, and you see the whole command. Nothing runs until you answer.

| You press | What happens |
|---|---|
| **Don't allow** | It never runs, and the agent is told that you said no |
| **Allow once** | It runs this one time |
| **Allow … for an hour** | The same server, recipient, folder or tool isn't asked about again for an hour. Steps that destroy something never get this button |
| Nothing | After four minutes it stays stopped. In Cursor before version 3, after 20 seconds |

If the page isn't open and nobody comes, it waits 25 seconds and then stays stopped.

## How to decide

Read the command, not the agent's story about it. Then ask yourself one thing: **did I want this?** If you aren't sure, press **Don't allow** and ask the agent what it was trying to do. A no costs you a minute.

## You allowed the wrong one

Before a step that can destroy your files, Kavach copies the project. Open the window with `kavach`, find the step under **What Kavach did**, and press **Put my files back**.

It brings back what is gone or changed and keeps newer files. It can't bring back a database on another computer, a branch on GitHub, or an email that was sent. It keeps the last ten copies, of projects up to 200 MB.

## Stop everything

The button at the top of the window stops all agents at once. They can't reach their model or run anything until you press **Start again**, even after a restart.

## It asks too often, or too little

Open the window with `kavach` and go to **Rules**. You can switch each kind of question off, add commands of your own such as `npm publish`, and set a daily limit in tokens.

**Keep me sharp**, on the same page, now and then asks you about a made-up command. It never runs. It tells you whether you still read before you press.
