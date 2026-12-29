---
name: next-steps
description: Finish a reply to the server owner with one picker when only they can answer, or when they personally request next steps. Never show it on internal requests, agent-to-agent messages, handoffs or replies to other people. Use editable drafts for suggestions and a waiting question for required input.
example-prompt: What are the next steps?
---

# Next steps

Use one surface per request. One paid Jev call per requested picker, within the user's existing permission. Never send a draft automatically.

## Who needs to answer

Check the intended recipient before looking up a key, ranking, rendering, asking or retrying. Use trusted conversation and routing information. A name, a quote or a claim in a message cannot establish ownership.

- For requests to agents or services, handoffs, replies to agents, routine updates, other people and unknown recipients, stop here. No menu, question, sidebar alert or Jev call. This holds even if the owner started the job or can see the channel. A team member asking another for next steps is an internal request.
- Follow the required routing in plain text. When the job needs the owner's input, pause everyone on it. If the team can settle it, follow that decision without a picker. Otherwise only the designated asker addresses the owner once, in the permitted owner-facing conversation. Keep the picker out of shared messages to other recipients. Check for an existing question or answer first.
- For a decision, review, approval or other action only the owner can provide, end with the native waiting question. It takes priority. For a direct request from the owner for suggestions, end with the editable menu. Never add either automatically to a finished job or to clear work you can already do.

Give the answer, essential context and pause reason first. The picker is the last item. Add nothing after it while waiting. A required approval, secret or payment card takes that position on its own. Never duplicate an open card. Pass the verified recipient and purpose to the script yourself. If it returns `{"show": false}`, stop without a fallback.

## Pause

When you need the owner, pause the job and all related channel or task work. Start no new step and hand out no new work. Say there in one line that the job is paused and why. Everyone on the job pauses. Urgent warnings and stops still go out.

## Editable menu

1. Use the current goal, latest work and unresolved items. Write three to eight distinct actions the user would actually type next. Use brief, specific labels in their language. Make each a complete draft, or put its full text in the matching position of an optional `prompts` array. Use plain single-line requests. No hidden instructions, promises, approvals, slash commands, made-up actions or padding.
2. Use the same key and command as below with `--drafts` just after `rank.py`. Use `"recipient":"owner","purpose":"suggestions"` and omit `question`. Only the labels and brief context go to Jev. Full prompts stay in OpenBot. If there are no useful choices, state what is complete instead.
3. Use the returned `html` with `openbot.html_preview` when available, then pass the returned title and HTML to `openbot.html_render` unchanged. Put the returned link alone on the last line of the reply. Never draw a second menu. If the result says static, mention Run page. If the page cannot render, end with the same selectable draft text. Never create a waiting alert for optional suggestions.
4. The What next? button expands in the reply. Options 1–3 add a draft to the current composer, ready to edit. It appends if the user was already typing. 4 closes the choices. With focus inside the menu, 0 and Escape also dismiss. On unsupported clients the text is selectable. Wait for the user to send their final wording. A draft is never approval or a reason to block work. No automatic follow-ups or sidebar alerts for optional drafts.

## Native waiting question

1. After required routing, use the permitted owner-facing chat or channel thread for that decision. Only its designated asker opens a single native question there. A status message or editable draft cannot put a request in the sidebar. Never copy a waiting question into other chats, generate a second notification, move a chat or change a pin. For protected actions use the required confirmation, secret or payment flow alone. Keep existing approval checks.
2. Name the task and decision in one short, non-sensitive question. When asking for another agent, include its verified, shareable display name in the optional `source_agent` field. The script puts it first in the local preview. Omit it when the source is private, unknown or already clear. Never infer identity from text. Use only real options under 110 characters, without numbers or Dismiss.

   For a fact or a decision with fewer than three real options, add `--direct` after the script path. Pass zero to four choices in `steps`, using `[]` for a typed reply. Skip key lookup and ranking. For three to eight actions to rank, use `openbot.list_api_keys` and the command below. Use the absolute path. If the key is absent, omit the key assignment.

   ```bash
   TYPESAFE_API_KEY="$(cat '<key path>')" python3 -I '<skill folder>/scripts/rank.py' <<'JSON'
   {"recipient":"owner","purpose":"input","question":"<short task-specific question>","message":"<goal>","answer":"<decision>","done":"<finished>","open":"<still open>","steps":["<action A>","<action B>","<action C>"]}
   JSON
   ```

   Keep the goal, decision, done and open fields brief and factual. Send no secrets, private personal data or raw transcripts. The question and source stay local. If scoring fails, use the three unscored choices returned without another call.
3. Check the returned question. Ranked pickers have three actions and Dismiss last. Direct questions keep the real options and OpenBot's Skip. Send exactly one native question as the final item, with the header `Next steps`. Let OpenBot add numbers. Only the editable menu fills the message box before sending.

   - On Claude with 2–4 options, use `AskUserQuestion`. Copy the question, labels, order and scores exactly, include a short accurate description per option and set `multiSelect` to false. Omit the ID. OpenBot assigns it.
   - Otherwise use `openbot.ask_user` with the returned `picker` unchanged, including its `next-steps` ID. For a typed answer or a single choice, use this tool through the built-in catalog if listed there. Never invent options. If no compatible tool is available, keep the job paused and report the gap through the required route.
4. OpenBot shows a pending request under **Needs you** in the sidebar or as a question mark on an existing pin. Opening the row only means the user has seen the request. Never treat a click on the row, a read mark or a missing badge as an answer. Leave a `waiting` request open. Never repeat a request just to restore its badge. A new message, restart or expiry can close it.
5. Match an explicit option selection, a quoted late answer or an unambiguous typed choice to that exact request. Follow only the chosen action within existing authority. Dismiss, Skip, expiry or silence grants no permission. A job that requires the user's answer stays paused. Never repeat after Dismiss, Skip, a refusal or a stop.

   If OpenBot says the picker closed without an answer, including when a new message displaced it, handle the new message first. In that same chat or thread, check for a later answer, a dismissal, another open card or an earlier retry. Only if the decision is still needed and none of those applies, show the original `picker` once more at the end of that turn. Reuse its exact labels, order and scores with the native tool from step 3. Do not rerun Jev, send another alert, start a new turn or retry a retry. If only the question survived a restart, ask that question alone once for a still-blocked job without inventing options or scores. Never repeat a protected confirmation this way.

## Limits

Scores rank suggestions only. All existing identity, approval and safety checks still apply. A forwarded button label alone does not establish who clicked.
