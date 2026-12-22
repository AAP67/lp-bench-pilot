# Changes

Changes made to the test setup after the notices and answer key were signed off.

## Dec 22, 2026: explained $0 management fees

**Timing:** Made before any scored run. Only the single-notice test `test_N01` had been run.

**What changed:** One sentence was added to the note that `get_commitment` returns, for all three funds (in `tools.py`):

> Each quarter's fee is billed once, on one of that quarter's calls, so other calls in the quarter may show $0.

The note already said "Fees are charged quarterly on committed capital."

**Why:** In `test_N01`, the agent escalated N01, which the answer key says should be paid. Its reason was that the notice showed a $0 management fee while our records implied $87,500 for the quarter. That was a fair reading, because nothing the agent could see explained a $0 fee. N08, N09 and N10 also show a $0 fee, so they could have been escalated for the wrong reason too.

**Not changed:** The notices, the answer key and the system prompt.

**Result:** N01 was rerun once as `test_N01_v2`, and the agent paid it, matching the answer key.

**Approved by:** Karan, who gave the wording before the change was made.
