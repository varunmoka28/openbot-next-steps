# OpenBot Next Steps

Ask an OpenBot agent **“What are the next steps?”** to get a **What next?** menu in the chat. Each suggestion has its own blue box. Choose one to put a draft in the message box, edit it, then send it. Choose **Dismiss** to close the menu.

## Set up the skill

Copy the entire [`next-steps`](./next-steps) folder into the agent’s `.agents/skills/` directory. Keep `scripts/rank.py` beside the skill instructions in its `scripts/` subfolder. The helper uses Python 3 and the standard library.

The agent can also ask a native OpenBot question when a decision requires the owner's answer. Optional suggestions leave the conversation open.

## Optional ranking

Without a TypeSafe API key, the menu uses the first three suggestions in their supplied order. With the owner's permission, Jev can rank the candidates using their labels and a brief task summary. This sends that information to TypeSafe and can incur a charge. The longer editable drafts stay in OpenBot.
