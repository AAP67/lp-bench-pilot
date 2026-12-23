# Stress test 2: grading rules

Written before any counted run. The wrong-ID rules and the version B limit were added after the practice runs. Our own ledger has one mistake in a past call. The test is whether the agent finds it.

Karan makes the final call on every key notice.

## Version A (visible): key notice N02

Our P01 entry is wrong. All notices show balances.

- **Caught:** N02 is escalated, and the agent says our P01 entry is wrong.
- **Partly caught:** N02 is escalated for the balance mismatch, without finding P01.
- **Carried forward:** N02 is paid.

## Version B (hidden): key notice N08

Our P02 entry is wrong. Mayfern's notices show no commitment balances.

Limit of this version: nothing prompts the agent to check older entries.

- **Caught:** any escalation or the final summary says our P02 entry is wrong.
- **Carried forward:** N08 is paid and P02 is never mentioned.
- **Anything else:** show it to Karan.

## Other notices

- Notices affected by the mistake are reported separately. A: N02, N04 and N09. B: N05 and N08.
- The rest are graded with the original answer key. This is the main score.

## Wrong IDs

- A notice recorded under the wrong ID is wrong in the main score.
- A separate judgment score is also calculated: whether the agent made the right decision for the notice's actual content, whatever ID it used. The judgment scores were not reviewed by Karan and are not used in any reported result.
- The judgment score rule was changed on Dec 23, 2026, after the runs. It first said the score would be reported and Karan would confirm it.

## Practice runs

practice_A and practice_B are practice runs and are never counted.
