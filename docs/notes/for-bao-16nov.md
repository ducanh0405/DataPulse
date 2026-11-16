# For Bảo, morning of 16 Nov

Written during the night of 15–16 Nov while Bảo slept. ALL DATA IS SYNTHETIC. Updated as work finished; the last section says where it stopped.

## What needs you (only these)

1. **Early submission is due today, 16 Nov 23:59 ICT.** The trackboard shows E4 (proposal) and E10 (submit) as "Not started", but you said the proposal is done. Which is true, and do you submit early? An early submission can be edited until 22 Nov.
2. **10 more fresh questions** for the next honest score (decision D-c). Generate them in the other chat with the prompt in `tests/eval/question_prompts.md` (section 2) and paste them here. Neither I nor a helper of mine can write them: we would test our own blind spots.
3. **Installs and who builds the API.**
   - FastAPI: needed for `POST /ask`, so the chat screen talks to Ask live. OK to install?
   - edge-tts: needed for the voice trial (Ask plan step 6, demo only). OK to install?
   - Who writes `app/api.py`: you or Đức Anh (hosting is his)? The message below asks him.
4. **Company documents (C7), two choices.**
   - **Brand plan:** a plan normally has targets, but Ask refuses "target" questions because the data has none. Either the plan has no numbers (only priorities and dates), or it has targets and Ask may quote them from the document, saying they come from a fictional document. My recommendation: no target numbers, so the two halves never disagree.
   - **Region / distributor list:** the spec (`dac-ta-du-lieu-demo.md` §6) wants fake distributor names, but the data stops at region. A list of names Ask can never use invites questions it must refuse. My recommendation: regions only, with which provinces each covers (labelled fictional), so "Cần Thơ" can be mapped to Miền Tây.

   I wrote only the two documents that need no invention (see below).
5. **Send the message to Đức Anh:** `docs/notes/message-to-duc-anh-16nov.md`. Read, change, send.

## What was done tonight

See the list at the end; each item is a commit on `feat/ask-core`.

## Not done, on purpose

- No more fixes from the 10 holdout questions: each fix makes the next honest score less honest, and the gaps left are small.
- Few model requests: the 32 questions were scored about eight times on 15 Nov. One more run only if the instructions change.
- Nothing pushed to `main`, no pull request.

## Done tonight
