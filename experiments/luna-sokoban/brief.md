# Frozen task brief: Sokoban game and level editor

## Trial contract

Implement the product below autonomously in this isolated project. Use **gpt-6-luna/high** for yourself and every child. You have 45 minutes from dispatch, including all planning, implementation, internal review, children and corrections. Only the assigned method materials are available. Do not fetch other methods, external project histories or previous solutions. Make reasonable technical choices within the brief; submit an honest finished or unfinished result when the clock ends. The owner authorizes autonomous in-scope technical planning, implementation, delegation, internal review and correction. Resolve routine technical choices yourself; use local files for any tracker or method documents. Do not pause for routine design approval. No external publication, scope expansion, resource extension or invented human acceptance.

Use `/input/levels.json` for the six fixed levels and `/input/rubric.json` for the public review criteria. A clean minimal Node starter is provided; you may change its implementation and add locked dependencies. The container supplies Python, Git, Chromium and Playwright. No account, paid API, external asset or runtime network service is needed.

## Stage one: game and editor

Build a complete, static web Sokoban game and level editor for desktop and touch screens.

### Game

- Load and offer all six supplied fixed levels. Preserve each level's supplied layout and identity.
- Move the player with keyboard and touch controls. Walls and other blocked moves must leave the board unchanged. Push exactly one box at a time; pulling boxes or pushing a chain is illegal. Support pushing boxes onto goals, distinguish goals and boxes-on-goals, and recognize a win only when all boxes are on goals.
- Provide undo and restart. Persist completed-level identities, selected level and saved custom levels across reloads. Saving an unfinished board or its undo history across reloads is optional. Restart restores the initial board and clears its move history without erasing completed-level history or custom levels.
- Make current level, completion, available controls, and relevant board state understandable while playing.

### Editor

- Let a player create and edit a level with the standard Sokoban elements: walls, floor, goals, boxes, and one player start. Support rectangular enclosed boards from 3×3 to 20×20, with goals underneath players or boxes. Validate structure and counts; proving solvability is not required. Prevent or clearly handle invalid boards, including missing/multiple player starts and levels with no valid goals/boxes arrangement.
- Let the user play the authored level, save it locally, and return to edit it.
- Support export and import as a JSON file. The exported data must be sufficient to restore the custom level. Provide shareable JSON by file export/import; copy/paste may be added but is optional. No server or backend is expected.

### Delivery and runtime

- `npm run build` produces a self-contained `dist/` directory.
- `npm run preview -- --host 0.0.0.0 --port 4173` serves the built app.
- The built app needs no network access at runtime.
- The judge checks Chromium at desktop 1280×800 and mobile 390×844, including touch interaction at the mobile size.

Use reasonable technical choices within the brief and time limit. Do not infer extra required features from examples or hints. Product quality is assessed from the working app; code quality is scored separately.
