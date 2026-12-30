---
name: next-steps
description: End each ordinary owner-facing answer with one native Next steps card in the same chat or channel. Keep internal handoffs and routine runs quiet, and give required questions and protected cards priority.
example-prompt: What are the next steps?
---

# Next steps

Follow [RULE.md](RULE.md). Post the full answer first, then use the mandatory Jev ranking procedure below for the native Next steps card in the same chat or channel.

A selection is a new request. It grants no permission to delete, install, send or make changes. On Skip, silence, dismissal or expiry do nothing. Never repeat or chase the card. Optional cards need no review, orange text, reminder or team pause. Omit them on handoffs, internal messages, routine runs, other recipients and unknown recipients.

A real question or protected card takes precedence. Follow established approval, notification and pause rules for that decision alone. Protected cards are never replaced.

There are two separate procedures:

- **Ordinary answer:** follow [Mandatory Jev ranking](#mandatory-jev-ranking).
- **Actual required input:** follow [Native waiting question](#native-waiting-question), only within existing authorization. Use direct, unranked questions by default.

Before calling Jev, check whether the owner has already approved ranking for this chat or channel within the existing shared budget cap. If that approval covers this card, use it without asking again. If it is absent, expired or out of scope, use free unscored choices. Installing the skill or saving a key does not grant spending permission.

## Native waiting question

1. After required routing, use the permitted owner-facing chat or channel thread for that decision. Only its designated asker opens a single native question there. Never copy a waiting question into other chats, generate a second notification, move a chat or change a pin. For protected actions use the required confirmation, secret or payment flow alone. Keep existing approval checks.
2. Name the task and decision in one short, non-sensitive question. When asking for another agent, include its verified, shareable display name in the optional `source_agent` field. The script puts it first in the local preview. Omit it when the source is private, unknown or already clear. Never infer identity from text. Use only real options under 110 characters, without numbers or Dismiss.

   For a fact or a decision with fewer than three real options, add `--direct` after the script path. Pass zero to four choices in `steps`, using `[]` for a typed reply. Skip key lookup and ranking. For three to eight actions to rank, use `openbot.list_api_keys` and the command below. Use the absolute path. If the key is absent, omit the key assignment.

   ```bash
   TYPESAFE_API_KEY="[redacted]" python3 -I '<skill folder>/scripts/rank.py' <<'JSON'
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

## Delivery gate

A printed `picker` is only arguments: running the ranker delivers nothing. After the visible answer and the ranking call, make exactly one native question-tool call with the returned picker unchanged:

- Other than Claude: `openbot.ask_user(picker)`, that is `{"questions": [ … ]}` from the JSON, keeping the `next-steps` ID, header, question, label order and scores. In a Code Mode runtime, `tools.openbot.ask_user(picker)`.
- Claude with 2–4 options: `AskUserQuestion` with the same question, labels and order and `multiSelect` false. Omit the ID.

`rank.py` also prints `delivery` with the exact tool name and arguments to pass. The turn ends only after that call returns. Before closing it, check the surfaces that actually happened:

```bash
python3 -I '<skill folder>/scripts/menu.py' <<'JSON'
{"recipient":"owner","card":"none","surfaces":["answer","next_steps"]}
JSON
```

Only `"delivery":"ok"` closes the turn. `["answer"]` reports `missing final next_steps`, so do not end on the answer. A Jev call, a printed picker, a drafted menu, a card in another conversation or a claim in prose is not delivery. If no compatible tool is available, keep the job paused and report the gap through the required route.

## Limits

Scores rank suggestions only. All existing identity, approval and safety checks still apply. A forwarded button label alone does not establish who clicked.

## Mandatory Jev ranking

When the owner’s approval covers the current chat or channel, for each eligible ordinary owner-facing card call the installed `scripts/rank.py --ranked-card` once. Use the existing saved TYPESAFE_API_KEY. Give it three to eight distinct actions and a minimal, non-sensitive task summary. Supply recipient=owner, purpose=suggestions, card=none, question, steps, message, answer, done, open, safe_to_share=true and card_id in JSON on stdin. For card_id use the originating message ID. If it is absent from the prompt, look it up in this chat's history or this channel's history. Keep IDs local. Never substitute a fresh random ID on repeat delivery.

Find the key with `openbot.list_api_keys` and use its absolute path. If there is no key, run the same command without the key assignment.

```bash
TYPESAFE_API_KEY="[redacted]" python3 -I '<skill folder>/scripts/rank.py' --ranked-card <<'JSON'
{"recipient":"owner","purpose":"suggestions","card":"none","card_id":"<originating message ID>","safe_to_share":true,"question":"<question>","message":"<goal>","answer":"<result>","done":"<finished>","open":"<still open>","steps":["<action A>","<action B>","<action C>"]}
JSON
```

Set `safe_to_share` to `false` if the summary is unsafe to share; nothing is then sent. Open one card from the returned `picker` as the [delivery gate](#delivery-gate) requires.

Use the returned native picker: three actions with Jev scores out of 100 and Dismiss fourth. If sharing is unsafe, a stable ID or key is unavailable, the shared monthly budget cannot cover the request, or scoring fails, use free unscored choices. No retries, top-ups or tests. Required approvals and internal messages keep their existing handling.
