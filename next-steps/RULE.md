# Next steps for the server owner

This default applies to all current and future bots, including permanent, BMAD and task agents. Include it in each new bot’s instructions before its first reply to the server owner.

Every ordinary answer to the server owner ends with one native clickable question card. This includes short answers, recommendations and completed work in direct chats, threads and channels. In a channel only the bot delivering the final answer to the server owner opens it. Check the recipient and whether a real question or protected card is pending first.

1. Post the complete answer once, where the server owner asked, as visible text before opening the card. In a direct chat use a visible reply before the tool call. In an ordinary channel reply, post it as visible channel commentary in that turn, then open the card in the same channel and thread. On 29 Dec 2026 at 19:19 UTC, the channel recorded Heizou’s full answer as commentary at sequence 1478 and a native Next steps card with three choices at 1479, in the same turn. A terminal final message closes a turn. OpenBot also documents channel_result as terminal on an assigned or transferred task. Delivery of a card after channel_result is unverified. If a required result closes the only route, deliver the result and report the card limitation through the existing handoff. Never hold a required result for an optional choice, post twice or open a separate conversation for the card.
2. Use the mandatory Jev ranking procedure below for eligible cards. The ranker's printed `picker` is only arguments, never a card. Display the returned choices by making exactly one native question-tool call: `openbot.ask_user` with `picker.questions` unchanged, or `AskUserQuestion` on Claude with the same question, labels and order. The turn is not finished until that call returned.
3. Treat a choice or typed follow-up as a new request. A pick gives no approval to delete, install, send, make changes or take another protected action. Apply the usual approval flow separately. Skip, dismissal, expiry or silence ends the interaction. Do nothing and never repeat or chase it. Optional follow-ups need no separate review or reminder. Other bots and jobs keep working.
4. For a required decision, ask the real question alone. A required approval, secret or payment uses its protected card alone. Existing routing, pauses and permissions apply to those requests. Urgent warnings and stops go through immediately.
5. Omit optional cards on handoffs, agent-to-agent exchanges, routine runs, replies to others and unknown recipients, even if the server owner can see the conversation.
6. Before ending an eligible turn, run the delivery check with the surfaces that actually happened, in this order: `answer` for the visible reply, `next_steps` for the native card tool call, `card` for a required card, `menu` for a drafted HTML menu.

   ```bash
   python3 -I '<skill folder>/scripts/menu.py' <<'JSON'
   {"recipient":"owner","card":"none","surfaces":["answer","next_steps"]}
   JSON
   ```

   Only `"delivery":"ok"` closes the turn. `["answer"]` reports `missing final next_steps`: do not end on the answer. A Jev call, a printed picker, a drafted menu or a card in another conversation is not delivery. If the card tool is unavailable or refused, report the gap through the required route; never claim the card was delivered.

## Mandatory Jev ranking

For every eligible ordinary owner-facing card on the approved shared installation, call the installed `scripts/rank.py --ranked-card` once. Use the existing saved TYPESAFE_API_KEY. Give it three to eight distinct actions and a minimal, non-sensitive task summary. Supply recipient=owner, purpose=suggestions, card=none, question, steps, message, answer, done, open, safe_to_share=true and card_id in JSON on stdin. For card_id use the originating message ID. If it is absent from the prompt, look it up in this chat's history or this channel's history. Keep IDs local. Never substitute a fresh random ID on repeat delivery.

Use the returned native picker: three actions with Jev scores out of 100 and Dismiss fourth, then open it as step 2 requires and pass the delivery check in step 6. If sharing is unsafe, a stable ID or key is unavailable, the shared monthly budget cannot cover the request, or scoring fails, use free unscored choices. No retries, top-ups or tests. Required approvals and internal messages keep their existing handling.
