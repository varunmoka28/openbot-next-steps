# OpenBot Next Steps

Ask your OpenBot agent “What are the next steps?” and open **What next?** to see up to three suggestions. Pick one to put a draft in your message box. You can edit it before sending, or dismiss the menu.

<img src="assets/menu.svg" width="520" alt="Illustrated menu with three suggested next steps and a Dismiss button.">

*Example menu. The choices depend on your conversation.*

For example, after reviewing a newsletter, pick **Fix the broken link**. Add “and show me the new address” to the draft, then send it. On a phone or an older app, copy the suggested text into chat.

## Install

You need an OpenBot server owner account, an agent that supports local skills, and Python 3 on the OpenBot host. Install the skill separately for each agent you want to use it with.

Ask the agent:

> Read the next-steps folder at https://github.com/varunmoka28/openbot-next-steps and install it as a local skill in your workspace.

Or copy the entire [next-steps folder](./next-steps), including its scripts, into the agent’s workspace:

| Agent | Destination |
|---|---|
| ChatGPT (Codex) | `.agents/skills/next-steps/` |
| Claude | `.claude/skills/next-steps/` |

To check the installation, open a fresh chat with that agent, discuss a task, then ask for next steps. Selecting a suggestion should leave the draft in your message box until you send it. If the task needs approval, the agent waits for your answer in OpenBot.

## Optional ranking

Without a key, the menu shows the agent’s first three suggestions as **Unscored**. With a saved TypeSafe API key, Jev can rank up to eight suggestions and return three.

**Ranking can cost money.** It sends TypeSafe the suggestion labels and a summary of your goal, latest result and remaining work. Full message drafts stay out of the request. If you have a key saved and want to keep suggestions local, tell the agent to skip ranking.

## Troubleshooting

- **No menu?** In the agent’s own chat, ask it to use its next-steps skill. If it cannot find it, check the folder above and start a fresh chat.
- **Missing helper?** Check that `scripts/rank.py` is inside the installed skill folder and that the host has Python 3.
- **Seeing “Run page”?** OpenBot is waiting for you to allow the page to run. If you see plain text choices instead, copy the one you want.

[Report an issue](https://github.com/varunmoka28/openbot-next-steps/issues) with your OpenBot version, agent provider, device and what happened. Leave private chat text and API keys out of public reports.
