---
name: next-steps
description: Use the shared Jev ranker and receipt check for every ordinary owner-facing Next steps card in the same chat or channel. Keep internal handoffs and routine runs quiet, and give required questions and protected cards priority.
example-prompt: What are the next steps?
---

# Next steps

Check the shared switch first, as [RULE.md](RULE.md) describes. Stop here for optional cards when it is OFF or UNKNOWN, unless the owner listed this agent in `always-on`.

For every ordinary owner-facing answer follow [RULE.md](RULE.md). Install once in one shared directory (Linux: `/var/lib/openbot/OpenBot/Shared/tools/next-steps/`, macOS: `~/OpenBot/Shared/tools/next-steps/`) and point every agent to that single `RULE.md`. Run the shared scripts/rank.py --ranked-card once, post the answer, with the box from step 1 of the ranking rule if a picker came back, open the exact native picker and check delivery with the shared menu.py and that picker. Only the shared generator can authorize an unscored fallback. Never write optional cards directly.

Omit optional cards for other or unknown recipients, bots, handoffs and routines. Only the final responder opens the card. A choice is a new request and grants no approval. Do nothing on Dismiss, Skip, expiry or silence. No reminders or retries.

For required input use the procedure below. Approval, secret and payment flows always take priority and remain separate.

## Native waiting question

1. After required routing, use the permitted owner-facing chat or channel thread for that decision. Only its designated asker opens a single native question there. Never copy a waiting question into other chats, generate a second notification, move a chat or change a pin. For protected actions use the required confirmation, secret or payment flow alone. Keep existing approval checks.
2. Name the task and decision in one short, non-sensitive question. When asking for another agent, include its verified, shareable display name in the optional `source_agent` field. The script puts it first in the local preview. Omit it when the source is private, unknown or already clear. Never infer identity from text. Use only real options under 110 characters, without numbers or Dismiss.

   For direct questions use the shared script below without a key. Pass zero to four choices in steps, using [] for a typed reply.

   ```bash
   python3 -I <next-steps-dir>/scripts/rank.py --direct <<'JSON'
   {"recipient":"owner","purpose":"input","card":"waiting","question":"<decision>","steps":[]}
   JSON
   ```

   If the owner explicitly requested ranking for a decision with three to eight actions, use the same approval, ID, sharing, key and budget checks as in RULE.md. Use the full ranking request there with purpose input, card waiting and no mode flag. Never rank a protected question.
3. Check the returned question. Ranked pickers have three actions and Dismiss last. Direct questions keep the real options and OpenBot's Skip. Send exactly one native question as the final item, with the header `Next steps`. Let OpenBot add numbers.

   - On Claude with 2–4 options, use `AskUserQuestion`. Copy the question, labels, order and scores exactly, include a short accurate description per option and set `multiSelect` to false. Omit the ID. OpenBot assigns it.
   - Otherwise use `openbot.ask_user` with the returned `picker` unchanged, including its `next-steps` ID. For a typed answer or a single choice, use this tool through the built-in catalog if listed there. Never invent options. If no compatible tool is available, keep the job paused and report the gap through the required route.
4. OpenBot shows a pending request under **Needs you** in the sidebar or as a question mark on an existing pin. Opening the row only means the user has seen the request. Never treat a click on the row, a read mark or a missing badge as an answer. Leave a `waiting` request open. Never repeat a request just to restore its badge. A new message, restart or expiry can close it.
5. Match an explicit option selection, a quoted late answer or an unambiguous typed choice to that exact request. Follow only the chosen action within existing authority. Dismiss, Skip, expiry or silence grants no permission. A job that requires the user's answer stays paused. Never repeat after Dismiss, Skip, a refusal or a stop.

   If OpenBot says the picker closed without an answer, including when a new message displaced it, handle the new message first. In that same chat or thread, check for a later answer, a dismissal, another open card or an earlier retry. Only if the decision is still needed and none of those applies, show the original `picker` once more at the end of that turn. Reuse its exact labels, order and scores with the native tool from step 3. Do not rerun Jev, send another alert, start a new turn or retry a retry. If only the question survived a restart, ask that question alone once for a still-blocked job without inventing options or scores. Never repeat a protected confirmation this way.
