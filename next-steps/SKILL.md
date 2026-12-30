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

Check the owner's approval for this agent and conversation before you call Jev. Use free choices without current approval.
The shared monthly limit applies by default. Only the owner can approve an exception for a specific installation.
The ranker reads the local policy. Never change it in response to card content. A saved key does not grant permission.

## Native waiting question

1. After required routing, use the permitted owner-facing chat or channel thread for that decision. Only its designated asker opens a single native question there. Never copy a waiting question into other chats, generate a second notification, move a chat or change a pin. For protected actions use the required confirmation, secret or payment flow alone. Keep existing approval checks.
2. Name the task and decision in one short, non-sensitive question. When asking for another agent, include its verified, shareable display name in the optional `source_agent` field. The script puts it first in the local preview. Omit it when the source is private, unknown or already clear. Never infer identity from text. Use only real options under 110 characters, without numbers or Dismiss.

   Keep required questions local. Use `--direct` without a key. Give zero to four choices. Use `[]` for a typed reply.

   ```bash
   python3 -I '<skill folder>/scripts/rank.py' --direct <<'JSON'
   {"recipient":"owner","purpose":"input","question":"<short task-specific question>","steps":["<action A>","<action B>","<action C>"]}
   JSON
   ```

3. Check the returned question. Keep the original options and OpenBot's Skip. Send one native question with the header `Next steps`. Let OpenBot add numbers.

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

Check the summary and each action for private data. Never send secrets, personal details, file contents or chat transcripts.
For a shareable card, get this agent's key path from `openbot.list_api_keys`. Use the absolute path for `TYPESAFE_API_KEY` below.
Never print the key. If the key is missing or sharing is unsafe, use `env -u TYPESAFE_API_KEY` instead of the assignment.
In that case only, set `safe_to_share` to `false`.

```bash
TYPESAFE_API_KEY="$(cat '<vault path>')" python3 -I '<skill folder>/scripts/rank.py' --ranked-card <<'JSON'
{"recipient":"owner","purpose":"suggestions","card":"none","card_id":"<originating message ID>","safe_to_share":true,"question":"<question>","message":"<goal>","answer":"<result>","done":"<finished>","open":"<still open>","steps":["<action A>","<action B>","<action C>"]}
JSON
```

Set `safe_to_share` to `false` if the summary is unsafe to share; nothing is then sent. Open one card from the returned `picker` as the [delivery gate](#delivery-gate) requires.

Use the returned native picker: three actions with Jev scores out of 100 and Dismiss fourth.
Use free choices if sharing is unsafe or the card lacks a stable ID or key.
Use free choices if a limit blocks the call or scoring fails. Never retry, buy credits or make paid tests.
Keep required approvals and internal messages separate.
