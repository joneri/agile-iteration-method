# Stage-two follow-up (keep sealed until stage one is frozen)

Add a way to record and replay a winning solution for any supplied fixed level or valid custom level.

- A recorded solution is the player's sequence of successful moves from that level's initial board. Undo removes undone moves from the recorded route; restart begins a new route. It can be replayed from the initial board with visible step-by-step progress, pause/resume, and reset-to-start controls.
- Recording tracks ordinary live play; capturing a recording adds no extra moves or state mutations. Recording controls or replaying must not contaminate the live game's undo history or saved progress. The live board, undo state, and saved progress remain unchanged by replay; replay state is separate.
- Handle a missing, malformed, incompatible, or no-longer-valid recording clearly and safely. If its level was edited after recording, identify the mismatch and do not silently claim the replay solves the edited level.
- Preserve all stage-one game and editor behavior and user data. Stage two is additive: do not replace or remove stage-one capabilities to make replay work.

The 15-minute stage-two budget includes all method-internal planning, review, children, coordination, and administration. Judge stage-two product quality against both the stage-one regression requirements and the replay requirements in the frozen rubric.
