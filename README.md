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

Ranking uses a short, shareable summary of the goal, result, completed work and open work, plus the candidates. The card ID stays local. A shared ledger reserves budget before each call and prevents a second reservation for the same card. The supplied configuration budgets **US$0.05 per month across the installation**. If the summary is private, the key or ledger is unavailable, the budget cannot cover the call, or scoring fails, the picker labels the choices **unscored**. [Ranking implementation](next-steps/scripts/rank.py)

**Optional exception to the limit:** the owner can create `uncapped-rankers.txt` beside `card-budget.sqlite3`, listing the full path of each approved `rank.py`, one per line. It must be a regular file owned by the account that runs the script, with permissions `0600`. Listed installations have no monthly ceiling, so their charges are not limited. Removing the line restores the limit. Usage records and duplicate checks still apply.

## Turn cards on or off

Cards are **ON by default**. Run the installed copy, `python3 -I <shared next-steps folder>/switch.py status|on|off` (for example `~/OpenBot/Shared/tools/next-steps/switch.py` on macOS), to read or change one setting for the installation. A copy run from a clone does not affect the installation. While it is OFF, no optional card is prepared and no optional-card Jev call is made. Required questions are not affected. To keep cards for chosen agents while OFF, list one agent ID per line in an `always-on` file beside the ledger.

`state`, `always-on` and `uncapped-rankers.txt` are local settings. Keep them when you update and keep them out of version control.

**Measuring picks and missing cards:** run `python3 -I <shared next-steps folder>/scripts/measure.py picks|missing` on demand (read-only against `openbot.db`); `missing` reads the owner member ID from `--owner-id` or a local mode-`0600` one-line `owner-id` file beside the ledger.

## Where the card appears

- **Direct chats, threads and channels.** The agent giving the final answer posts it first, then opens one card in the same conversation before the turn closes.
- **Questions and approvals.** When the agent needs a decision, the required question or approval takes priority. A follow-up selection starts a request. Spending, deletion and other protected actions still require their own approval.
- **Handoffs and automated runs.** These skip the optional card. Dismiss, Skip or expiry ends the interaction.

## Install or update

Install once in a single shared directory so every agent reads the same rule and runs the same scripts without per-agent copies or version drift.

1. Copy the complete [next-steps folder](next-steps) once into OpenBot’s shared tools directory:

   | Platform | Shared destination |
   |---|---|
   | Linux server | `/var/lib/openbot/OpenBot/Shared/tools/next-steps/` |
   | macOS | `~/OpenBot/Shared/tools/next-steps/` |

2. Reference that single `RULE.md` once in OpenBot’s shared server rules (`OpenBot/Shared/agent-rules.md`):

   > After each ordinary answer to the server owner, follow `OpenBot/Shared/tools/next-steps/RULE.md`: run `scripts/rank.py --ranked-card` once with `card_id`, `ranking_approved`, and `safe_to_share`, open one native card (`openbot.ask_user` or `AskUserQuestion`) with the returned picker, and verify delivery with `scripts/menu.py` passing `card_id` and `picker`. Give required questions and protected cards priority.

3. For scored cards, provision a shared SQLite ledger (`card-budget.sqlite3` with table `cards(id TEXT PRIMARY KEY NOT NULL, month TEXT NOT NULL, tokens INTEGER NOT NULL CHECK(tokens BETWEEN 1 AND 65536))`), configure the approved `TYPESAFE_API_KEY`, and ensure access to a native question tool. Local content-free receipts are stored in `ranking-receipts/` beside the ledger so `scripts/menu.py` verifies that the delivered picker matches the ranking or fallback decision. [Delivery rules](next-steps/RULE.md)

<details>
<summary><b>An answer appeared without a card</b></summary>

Check whether the reply was eligible, whether the agent read the shared `RULE.md`, and whether it has a native question tool. Running the Jev ranker or printing its picker is not delivery: the agent must call `openbot.ask_user` (or `AskUserQuestion` on Claude) with the returned picker before its turn closes, then pass the receipt-verified delivery check in `scripts/menu.py` (`card_id`, `surfaces`, and actual `picker`). Delivery after a terminal channel result remains unverified. [Delivery rules](next-steps/RULE.md)

</details>
