# Next steps for the server owner

Use this shared procedure in all current and future agents, including BMAD and task agents. It applies to short answers, recommendations and completed work in direct chats, threads and channels. Include this rule before a new agent first replies to the server owner. Install once in one shared directory (Linux: `/var/lib/openbot/OpenBot/Shared/tools/next-steps/`, macOS: `~/OpenBot/Shared/tools/next-steps/`) and reference it from the shared server rules so every agent uses the same files without per-agent copies.

## Check the shared switch first

Run `python3 -I <next-steps-dir>/switch.py status` before preparing an optional card. ON is the default. When it prints OFF or UNKNOWN, send the normal answer only: no optional card and no Jev call. Required questions, approvals, secrets and payments are not affected.

Change the switch only when the owner asks: `switch.py on` or `switch.py off`. Likewise, never create or edit `always-on` or `uncapped-rankers.txt` unless the owner asks. Both keep the installation and its records.

The owner may name agents that keep cards while the switch is OFF. List one agent ID per line in a local `always-on` file in the shared directory. A listed agent skips the OFF stop and follows the rest of this rule. Pass its `agent_id` in the ranking input, or run the command from that agent's own folder.

## Decide who should get a card

Only the final responder to a verified owner opens one optional card, in that exact conversation. Omit optional cards on handoffs, agent messages, routine runs, replies to others and unknown recipients, even if the server owner can see them. Pass urgent warnings and stops through immediately.

A required question takes priority. Only the designated asker asks it, following the existing routing, notification and pause rules. Use the protected flow alone for approvals, secrets and payments. Ask for facts and genuine decisions directly. Never label optional follow-ups as required input to skip ranking. Never send a protected question to Jev.

## Mandatory Jev ranking

1. Post the complete answer once before the card. In a channel use visible commentary in the same thread. A terminal final message or channel_result closes the turn, so use the card before closing when permitted. If a required result closes the only route, deliver it and report the gap through the existing handoff. Never hold a required result for a choice or open a separate conversation.

   Do steps 2 to 4 before you post that answer. If they return a picker to show, end the answer with this bar, alone on its last line and directly above the card, so the owner sees where the answer stops. No picker, `show` false or an error: post the answer without the bar. Copy it exactly, every character, and post it as normal message text, not as code:

   ```text
   $\textcolor{#9775FA}{\rule[-0.55em]{0.6em}{1.8em}}\textcolor{#2B1D5C}{\rule[-0.55em]{17.4em}{1.8em}}\kern{-16.7em}\raisebox{0em}{\textcolor{#FFFFFF}{\textsf{\textbf{WHAT NEXT?}}}}$
   ```

   This holds even where a reply style avoids colour or formulas. Use this bar for nothing else. No bar without an optional card: not on required questions, approvals, secrets or payments, not in messages between agents or automatic updates, and not on closing text after the card.
2. Set card_id by what you are answering. Each request gets its own card.
   - A typed message: the original human message ID. Recover it from this conversation's history if absent. For a channel use the originating request message ID, never a task, thread, agent or reply ID.
   - A pick, or a typed reply, on a Next steps card: the ID of that answered card, not the earlier message ID. Copy it exactly from this conversation's history (openbot.history_read, or openbot.channel_history in a channel). Its ID starts with `question-prompt:` and it shows as answered: `questionStatus: answered` in openbot.history_read, `questionPrompt.resolution.status: "answered"` in openbot.channel_history. Take the card that was just answered. After answering the pick, offer one new card under that ID, with the same checks as any other.
   - Dismiss, Skip, a cancelled or expired card, or no answer: no new card.

   If the ID is genuinely unavailable after lookup, pass JSON null. For a pick, do not fall back to the earlier message ID. Keep IDs local. Never make up or alter an ID, and never repeat a dismissed card.
3. Set ranking_approved from the existing owner approval for this conversation and the spending limit (the shared cap, or the owner's recorded exception). Reuse an applicable approval without asking again. Set it to false if absent, expired, out of scope or a no-spend instruction applies. A key, installation or request to fix routing grants no spending permission. Set safe_to_share to false unless it is safe to send all candidate labels and the minimal goal, result, done and open summaries. Exclude secrets, private data and raw transcripts. The question and source stay local.
4. For an approved, shareable card with an ID, locate the saved TYPESAFE_API_KEY via openbot.list_api_keys. Use only its returned absolute path in the environment assignment below. Omit that assignment if unavailable or ineligible. Never display the value. Run the shared command once for every ordinary card, including a free fallback. Replace all placeholders and set both booleans to the actual decisions. Provide three to eight distinct actions without scores, numbering or Dismiss. **Every action must be specific:** it names the exact thing to do and follows from this request, its result or a point left open, for example "Add the missing suppliers to the Excel file". Never offer a general one that fits any conversation, such as "Review open threads", "Check the status", "Summarise progress" or "Wait". If fewer than three come to mind, look again at what is unfinished, unchecked or was asked earlier in this conversation. Specific never means private: the sharing limits in step 3 stay.

```bash
TYPESAFE_API_KEY="$(cat '<key path>')" python3 -I <next-steps-dir>/scripts/rank.py --ranked-card <<'JSON'
{"recipient":"owner","purpose":"suggestions","card":"none","card_id":"<card_id from step 2>","ranking_approved":true,"safe_to_share":true,"question":"<short local question>","message":"<goal>","answer":"<result>","done":"<finished>","open":"<remaining>","steps":["<action A>","<action B>","<action C>"]}
JSON
```

All actions are scored together in one Jev call. The top three show Jev scores out of 100 with Dismiss fourth. Only the generator may issue unscored choices for missing approval, restricted sharing, missing ID or key, budget or ledger limits, or a scoring failure. It records the reason locally. No retries, top-ups or tests. If show is false, do not open a second card. On a generation error, report the gap without inventing a substitute. Never use a handwritten picker, HTML, --direct, old local scripts or an extra provider call for optional suggestions.

## Deliver and check

Use exactly one native question call with the returned picker. For openbot.ask_user pass picker.questions unchanged, keeping the next-steps ID. For Claude AskUserQuestion use the same header, question, labels and order, short accurate descriptions and multiSelect false. Omit the ID. Let OpenBot number the choices. A printed picker or a Jev response alone delivers nothing.

After the native call returns, run `python3 -I <next-steps-dir>/scripts/menu.py` with JSON on stdin. Supply recipient, card, card_id, surfaces and picker. Use the same card_id and pass the **actual** native tool arguments as picker, including its questions array. Claude may omit the ID and add option descriptions. The check matches the ID and picker to the Jev or fallback receipt. A list of surfaces alone cannot pass for optional cards.

Record only observed surfaces in order. Use answer for visible text, next_steps for the native optional call, card for a required card and menu for HTML. An ordinary delivery has ["answer","next_steps"]. After a pick, record only what came after that pick, not the card that was picked from. Only delivery "ok" confirms the check. Report a refusal, omission or mismatch through the existing route. Never retry a call or card to fix the record, or claim a card appeared without evidence.

A pick or typed follow-up is a new request. It gives no permission to delete, install, send, pay or make changes. A paused step may be offered as a choice. Never ask the server owner in prose to type or repeat a command to restart it. Skip, Dismiss, expiry or silence ends the interaction. No reminders, extra review, orange question text or team pause for optional follow-ups.
