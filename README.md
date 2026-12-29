# OpenBot Next Steps

![OpenBot Next Steps, illustrated with a stack of choices and a pointer](assets/banner.svg)

<p align="center"><i>When your agent finishes an answer, choose where the conversation goes next.</i></p>

<p align="center"><a href="#see-it-in-action">See it in action</a> · <a href="#install-or-update">Install or update</a> · <a href="next-steps/RULE.md">Delivery rules</a></p>

## See it in action

<p align="center"><img src="assets/menu.svg" width="690" alt="Example: the agent finds two broken links. Selecting Show the links immediately sends that follow-up in the same chat."></p>

<p align="center"><i>Illustrated example of a native card. Choose a follow-up to send it, or use Skip to finish.</i></p>

The agent offers two or three choices based on its answer. In a channel, the agent giving the final answer opens the card in that thread. The default card is free and unranked. A request involving deletion, payment or another protected action still goes through its usual approval.

## Ranked choices with Jev

The owner can opt into one paid TypeSafe Jev call per card. Jev scores the candidate actions against a short summary of the task. The card displays the top three in order, each labeled **Jev …/100**, followed by **4. Dismiss**. A score measures relevance to the task. If ranking is unavailable, the choices are labeled unscored. [Setup and data handling](next-steps/SKILL.md#optional-jev-ranking).

## Install or update

1. Copy the complete [next-steps folder](next-steps) to the agent’s workspace. For an update, replace the previous skill files in the same folder.

   | Agent | Skill folder |
   |---|---|
   | ChatGPT (Codex) | `.agents/skills/next-steps/` |
   | Claude | `.claude/skills/next-steps/` |

2. Add this line to the agent’s standing instructions:

   > After each ordinary answer to the server owner in a chat, thread or channel, use the installed next-steps skill to open its native card in that conversation.

3. Start a fresh turn and ask the agent to summarize something. Pick a follow-up from the card. Your choice should arrive as a new request without pressing Enter.

<details>
<summary><b>Why might a card be missing?</b></summary>

A required question or approval gets its own card. Internal handoffs and automated runs stay quiet. For an ordinary reply, check that the agent has a native question tool and that its chat and channel instructions point to the installed skill. The agent must open the card before its turn closes. Delivery after a terminal channel result is unverified.
</details>

<details>
<summary><b>Why do I still see the old editable menu?</b></summary>

Earlier replies keep the menu they originally displayed. If a new reply uses it too, check for an older copy of the skill or a channel instruction that still asks for an HTML menu.
</details>

[Read the skill](next-steps/SKILL.md) · [Report an issue](https://github.com/varunmoka28/openbot-next-steps/issues)

Ranked cards share one monthly budget across an installation. A missing ledger or exhausted allowance yields free choices.
