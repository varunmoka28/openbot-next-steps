# OpenBot Next Steps

After an agent answers you, a **Next steps** card offers two or three follow-ups. Click one to send your choice immediately, or use **Skip** to finish. For example, after a disk report you might choose **Show the largest folders**. A selection starts a request. Actions that require approval still use their own confirmation.

## Install or update

Copy the entire [next-steps folder](./next-steps) into each agent’s workspace. For an update, replace the previous skill files at the same path.

| Agent | Destination |
|---|---|
| ChatGPT (Codex) | `.agents/skills/next-steps/` |
| Claude | `.claude/skills/next-steps/` |

Add this line to the agent’s standing instructions so it uses the skill after ordinary replies:

> After each ordinary answer to the server owner in a chat, thread or channel, follow the installed next-steps skill and open its native card in that conversation.

## Where the card appears

In channels, the agent giving the final answer opens the card. Required questions and approval cards take priority. Internal handoffs and automated runs stay quiet. Optional choices are unranked and need no API key or paid scoring service.

## Troubleshooting

If a new reply still shows the old editable menu, check the installed skill and any channel instructions, then start a fresh turn. Earlier replies retain their original menus. The skill uses OpenBot’s native question tool. Delivery depends on the agent invoking it before the turn closes. Delivery after a terminal channel result is unverified.

[Read the delivery rule](next-steps/RULE.md) · [Report an issue](https://github.com/varunmoka28/openbot-next-steps/issues)
