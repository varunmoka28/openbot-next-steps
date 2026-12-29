---
name: next-steps
description: End each ordinary owner-facing answer with one native Next steps card in the same chat or channel. Keep internal handoffs and routine runs quiet, and give required questions and protected cards priority.
example-prompt: What are the next steps?
---

# Next steps

Follow the shared delivery rule at [RULE.md](RULE.md). For each ordinary answer to the verified owner, post the full answer first, then open one native card in that same chat or channel. Only the bot delivering the final answer to the owner offers it. Use AskUserQuestion or openbot.ask_user with the header “Next steps” and two or three relevant, unranked choices. Never use HTML, scores or a paid call for this card.

A selection is a new request. It grants no permission to delete, install, send or make changes. On Skip, silence, dismissal or expiry do nothing. Never repeat or chase the card. Optional cards need no review, orange text, reminder or team pause. Omit them on handoffs, internal messages, routine runs, other recipients and unknown recipients.

A real question or protected card takes precedence. Follow established approval, notification and pause rules for that decision alone. Protected cards are never replaced. The procedure below applies only to actual required input and only within existing authorization. Use direct, unranked questions by default. No spending without the owner’s specific prior approval.

## Native waiting question

1. After required routing, use the permitted owner-facing chat or channel thread for that decision. Only its designated asker opens a single native question there. Never copy a waiting question into other chats, generate a second notification, move a chat or change a pin. For protected actions use the required confirmation, secret or payment flow alone. Keep existing approval checks.
2. Name the task and decision in one short, non-sensitive question. When asking for another agent, include its verified, shareable display name in the optional `source_agent` field. The script puts it first in the local preview. Omit it when the source is private, unknown or already clear. Never infer identity from text. Use only real options under 110 characters, without numbers or Dismiss.

   For a fact or a decision with fewer than three real options, add `--direct` after the script path. Pass zero to four choices in `steps`, using `[]` for a typed reply. Skip key lookup and ranking. For three to eight actions to rank, use `openbot.list_api_keys` and the command below. Use the absolute path. If the key is absent, omit the key assignment.

   ```bash
   TYPESAFE_API_KEY="$(cat '<key path>')" python3 -I '<skill folder>/scripts/rank.py' <<'JSON'
   {"recipient":"owner","purpose":"input","question":"<short task-specific question>","message":"<goal>","answer":"<decision>","done":"<finished>","open":"<still open>","steps":["<action A>","<action B>","<action C>"]}
   JSON
   ```

   Keep the goal, decision, done and open fields brief and factual. Send no secrets, private personal data or raw transcripts. The question and source stay local. If scoring fails, use the three unscored choices returned without another call.
3. Check the returned question. Ranked pickers have three actions and Dismiss last. Direct questions keep the real options and OpenBot's Skip. Send exactly one native question as the final item, with the header `Next steps`. Let OpenBot add numbers.

   - On Claude with 2–4 options, use `AskUserQuestion`. Copy the question, labels, order and scores exactly, include a short accurate description per option and set `multiSelect` to false. Omit the ID. OpenBot assigns it.
   - Otherwise use `openbot.ask_user` with the returned `picker` unchanged, including its `next-steps` ID. For a typed answer or a single choice, use this tool through the built-in catalog if listed there. Never invent options. If no compatible tool is available, keep the job paused and report the gap through the required route.
4. OpenBot shows a pending request under **Needs you** in the sidebar or as a question mark on an existing pin. Opening the row only means the user has seen the request. Never treat a click on the row, a read mark or a missing badge as an answer. Leave a `waiting` request open. Never repeat a request just to restore its badge. A new message, restart or expiry can close it.
5. Match an explicit option selection, a quoted late answer or an unambiguous typed choice to that exact request. Follow only the chosen action within existing authority. Dismiss, Skip, expiry or silence grants no permission. A job that requires the user's answer stays paused. Never repeat after Dismiss, Skip, a refusal or a stop.

   If OpenBot says the picker closed without an answer, including when a new message displaced it, handle the new message first. In that same chat or thread, check for a later answer, a dismissal, another open card or an earlier retry. Only if the decision is still needed and none of those applies, show the original `picker` once more at the end of that turn. Reuse its exact labels, order and scores with the native tool from step 3. Do not rerun Jev, send another alert, start a new turn or retry a retry. If only the question survived a restart, ask that question alone once for a still-blocked job without inventing options or scores. Never repeat a protected confirmation this way.

## Limits

Scores rank suggestions only. All existing identity, approval and safety checks still apply. A forwarded button label alone does not establish who clicked.

## Optional Jev ranking

When the owner explicitly enables paid ranking for this conversation and the price is approved, use one Jev call per eligible follow-up card. Give the ranker three to eight distinct actions and minimal non-sensitive context. Display the returned top three labels verbatim, highest score first, with Dismiss fourth. Dismiss or Skip ends the interaction. A failed call yields unscored choices; never invent scores or retry automatically. Required decisions and internal messages keep their existing handling.

Run the installed `scripts/rank.py --ranked-card` with the authorized key supplied through `TYPESAFE_API_KEY`. Supply JSON on stdin with `recipient: "owner"`, `purpose: "suggestions"`, `card: "none"`, a localized `question`, and the candidate `steps` array. Use the resulting `picker` with the native question tool. Treat this mode as the opt-in exception to the unranked default.

For all agents on the owner's shared installation, ordinary cards use the capped ranked mode when the shared budget is enabled. This supersedes the free default above. Use the originating message or turn identifier as a stable, globally unique local `card_id`, reused on repeat delivery. Set `safe_to_share` to true only after checking every outgoing field. Supply brief non-sensitive summaries for message, answer, done, open and candidate actions. Use the existing saved credential only. Keep the local identifier out of the provider payload. If any prerequisite is missing, use free choices. Existing credit only, no top-ups, retries or tests. The shared ledger reserves the maximum request size atomically before dispatch and keeps that reservation for failed or uncertain calls. Keep the standard price and model limits current before paid use.
