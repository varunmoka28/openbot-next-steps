# OpenBot Next Steps

![OpenBot Next Steps — Pick up where the answer ends](assets/banner.svg)

**Choose what your agent does next, right where it answered.** After an ordinary reply, Next Steps opens a native OpenBot card in the same conversation. Pick one of three follow-ups to send it as your next request, or choose **4. Dismiss** to finish.

[Watch the card](#from-answer-to-follow-up) · [Compare card states](#ranked-and-unscored-cards) · [Install the skill](#install-or-update)

## From answer to follow-up

Your agent checks a draft and finds two broken links. You want to see which ones. One click on **Show the broken links** sends that request in the same thread.

<p align="center"><img src="assets/menu.svg" width="660" alt="Animated example. An agent reports two broken links. A pointer selects Show the broken links from three Jev-ranked choices, and the selection appears as the next user message."></p>

The **agent writes the suggestions** using the work it just finished and what remains open. **Jev ranks them.** On an approved installation, the skill submits three to eight candidate actions in one call. It displays the top three in descending order, each with a relevance score out of 100. A higher score means Jev expects that action to move the current task forward.

## Ranked and unscored cards

| Jev ranking available | Free fallback |
|:---:|:---:|
| ![Ranked card with three scored actions and Dismiss](assets/ranked-card.png) | ![Fallback card with the same actions labeled unscored and Dismiss](assets/offline-card.png) |
| The highest-scoring action appears first. | The agent’s first three suggestions keep their original order. |

*The animation and snapshots illustrate the native picker. Scores in this link-review example are illustrative.*

Jev receives the candidate actions and a short task summary. The agent must check both for private details before marking the card safe to share. The ranker checks that flag, not the content. The card ID stays in a local ledger that records usage and prevents a second call for the same card.

The default limit is **US$0.05 per UTC month across the installation**. Choices stay **unscored** if the agent has not marked the card safe to share, the key or ledger is missing, the limit blocks the call or scoring fails. [Ranking implementation](next-steps/scripts/rank.py)

**Optional exception:** With the owner's approval, create `uncapped-rankers.txt` beside `card-budget.sqlite3`. List the full path to each approved `rank.py`, one per line. Use a regular file owned by the account running the script, with permissions `0600`. Keep it out of version control. Anyone who can run a listed script with a valid key can incur charges without a monthly ceiling. Remove a path to restore the default for that script. Usage records and duplicate checks still apply.

## Where the card appears

- **Direct chats, threads and channels.** The agent giving the final answer posts it first, then opens one card in the same conversation before the turn closes.
- **Questions and approvals.** When the agent needs a decision, the required question or approval takes priority. A follow-up selection starts a request. Spending, deletion and other protected actions still require their own approval.
- **Handoffs and automated runs.** These skip the optional card. Dismiss, Skip or expiry ends the interaction.

## Install or update

**Upgrading on macOS:** The ledger now lives at `~/OpenBot/Shared/tools/next-steps/card-budget.sqlite3`. If you used the old ledger under `/var/lib/openbot/OpenBot/Shared/tools/next-steps/`, pause ranking and transfer the existing ledger with a SQLite backup. Do not overwrite another ledger or start with an empty one. You need the original records to prevent duplicate calls. The Linux path has not changed.

1. Copy the complete [next-steps folder](next-steps) into the workspace for each agent that should offer cards. Update an existing installation by replacing its skill files in place.

   | Agent runtime | Destination |
   |---|---|
   | Codex | `.agents/skills/next-steps/` |
   | Claude | `.claude/skills/next-steps/` |

2. Add the delivery instruction to the agent’s standing instructions.

   > After each ordinary answer to the server owner, use the installed Next Steps skill to open one native card in the same chat, thread or channel. Give required questions and approvals priority.

3. For scored cards, the installation needs its approved TypeSafe key, a provisioned shared budget ledger, and access to a native question tool. The skill documents the input and fallback behavior. [Jev setup](next-steps/SKILL.md#mandatory-jev-ranking)

<details>
<summary><b>An answer appeared without a card</b></summary>

Check whether the reply was eligible and whether the responding agent has the skill and a native question tool. Running the Jev ranker or printing its picker is not delivery: the agent must call `openbot.ask_user` (or `AskUserQuestion` on Claude) with the returned picker before its turn closes, then pass the delivery check in `next-steps/scripts/menu.py`. Delivery after a terminal channel result remains unverified. [Delivery rules](next-steps/RULE.md)

</details>
