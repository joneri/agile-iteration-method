"use strict";

// Setup remains readable without JavaScript. Enhance it with keyboard tabs.
const preparation = document.querySelector("[data-preparation]");
let activatePreparation = () => {};
if (preparation) {
  const tabList = preparation.querySelector("[data-preparation-tabs]");
  const tabs = [...preparation.querySelectorAll("[data-preparation-tab]")];
  const panels = [...preparation.querySelectorAll("[data-preparation-panel]")];
  activatePreparation = (id, { focus = false, remember = false } = {}) => {
    const selected = tabs.find(tab => tab.dataset.preparationTab === id);
    if (!selected) return;
    for (const tab of tabs) {
      const active = tab === selected;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
    }
    for (const panel of panels) panel.hidden = panel.id !== id;
    if (focus) selected.focus();
    if (remember) history.replaceState(null, "", `#${id}`);
  };
  tabList.setAttribute("role", "tablist");
  for (const tab of tabs) {
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", tab.dataset.preparationTab);
    tab.addEventListener("click", () => activatePreparation(tab.dataset.preparationTab, { remember: true }));
    tab.addEventListener("keydown", event => {
      const index = tabs.indexOf(tab);
      const next = {
        ArrowRight: (index + 1) % tabs.length,
        ArrowLeft: (index + tabs.length - 1) % tabs.length,
        Home: 0,
        End: tabs.length - 1,
      }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      activatePreparation(tabs[next].dataset.preparationTab, { focus: true, remember: true });
    });
  }
  for (const panel of panels) {
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", `${panel.id}-tab`);
    panel.tabIndex = 0;
  }
  preparation.dataset.preparationReady = "true";
  tabList.hidden = false;
  preparation.querySelector("[data-preparation-scroll-hint]").hidden = false;
  activatePreparation("new-project");
}

// Reveal the actual destination of links, including closed setup/agent details.
function revealHashTarget() {
  let target;
  try { target = document.getElementById(decodeURIComponent(location.hash.slice(1))); }
  catch (_error) { return; }
  if (!target) return;
  const panel = target.closest("[data-preparation-panel]");
  if (panel) activatePreparation(panel.id);
  for (let node = target; node; node = node.parentElement) {
    if (node.tagName === "DETAILS") node.open = true;
  }
  requestAnimationFrame(() => target.scrollIntoView({ block: "start" }));
}
window.addEventListener("hashchange", revealHashTarget);
revealHashTarget();

let copyRevision = 0;
for (const button of document.querySelectorAll("[data-school-copy]")) {
  const source = document.getElementById(button.dataset.schoolCopy);
  const status = button.parentElement.querySelector(".school-copy-status");
  if (!source || !status) continue;
  button.hidden = false;
  button.addEventListener("click", async () => {
    const current = ++copyRevision;
    document.querySelectorAll(".school-copy-status").forEach(element => { element.textContent = ""; });
    try {
      await navigator.clipboard.writeText(source.textContent);
      if (current !== copyRevision) return;
      const destination = button.dataset.copyTarget === "terminal"
        ? "your project’s terminal" : "your coding agent’s chat";
      status.textContent = `Copied. Paste into ${destination}.`;
    } catch (_error) {
      if (current !== copyRevision) return;
      const range = document.createRange();
      range.selectNodeContents(source);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = "Text selected. Use your keyboard or browser menu to copy it.";
    }
  });
}

const checkFeedback = {
  outcome: {
    button: "A Save button is only one part. It could show ‘Saved’ while Play opens another puzzle. Try the other request: it gives you a whole journey to verify.",
    journey: "Yes. You can create, save, reopen and solve the same puzzle. That gives you an observable result, rather than only a working control.",
  },
  plan: {
    reload: "That repeats the reload route. Reloading may fetch correct data and hide an old board left in the original tab. Try a check before the reload.",
    live: "Yes. Immediate Play tests the still-open view. A correct save and a passing reload test cannot tell you which board that view uses.",
  },
  authority: {
    expand: "That adds scope and resources you kept for yourself. The agent should bring you the proposed change and its cost before proceeding. Try the action inside the existing agreement.",
    correct: "Yes. Correcting immediate Play is inside the agreed save-and-play result. The agent can continue within the approved limits; a new account feature or extra resources needs your decision.",
  },
  review: {
    repeat: "That repeats the author’s route. A different person running the same reload check could miss the same bug. Try a review that starts from the player’s original task.",
    challenge: "Yes. The reviewer keeps the original tab open and chooses two different boards. This can disagree with the author’s passing reload test using evidence from the player’s actual next action.",
  },
  acceptance: {
    accept: "A passing reload check leaves the known immediate-Play failure unresolved. Ask for the agreed behavior to be corrected and checked before accepting. Try the other response.",
    correct: "Yes. You named the version, action, actual result and expected result. The agent can reproduce the problem, correct it and return with evidence so you can retest before deciding.",
  },
};
for (const check of document.querySelectorAll("[data-check]")) {
  const feedback = check.querySelector("[data-feedback]");
  check.querySelector("[data-exercise-actions]").hidden = false;
  check.addEventListener("click", event => {
    const button = event.target.closest("[data-answer]");
    if (!button || !check.contains(button)) return;
    const message = checkFeedback[check.dataset.check]?.[button.dataset.answer];
    if (!message) return;
    for (const choice of check.querySelectorAll("[data-answer]")) {
      choice.setAttribute("aria-pressed", String(choice === button));
    }
    feedback.textContent = message;
  });
}

const trials = document.querySelector("#trials");
if (trials) {
  const board = document.querySelector("#live-board");
  const state = document.querySelector("#board-state");
  const caption = document.querySelector("#board-caption");
  const observation = document.querySelector("#observation");
  const reset = document.querySelector("#reset-trials");
  const takeaway = document.querySelector("#trial-takeaway");
  const results = {
    now: document.querySelector("#result-now"),
    reload: document.querySelector("#result-reload"),
  };
  const tried = new Set();
  trials.hidden = false;
  reset.hidden = false;
  trials.addEventListener("click", event => {
    const button = event.target.closest("[data-trial]");
    if (!button) return;
    const immediate = button.dataset.trial === "now";
    tried.add(button.dataset.trial);
    board.classList.toggle("stale", immediate);
    board.classList.add("moved");
    state.textContent = immediate
      ? "Previous board used · A wrong Harbor win"
      : "Saved Harbor loaded · 2 pushes still needed";
    board.setAttribute("aria-label", immediate
      ? "After immediate Play: the previous board reaches the goal in one rightward push. Wrongly credited as a Harbor win."
      : "After reload then Play: correct Harbor, box in square 3 and goal in square 5. Two rightward pushes remain.");
    caption.textContent = immediate
      ? "One push won the old board. Harbor should need three."
      : "Reload replaced the old board with saved Harbor.";
    const feedback = immediate
      ? "You played without reloading. One push won on the previous board, but the game credited Harbor. That is the bug: saved Harbor needs three pushes."
      : "You reloaded, then played. Correct Harbor loaded; one push left two more to win. This route works because reload replaced the old board. It does not prove immediate Play worked.";
    const nextStep = tried.size === 2
      ? "Compare your two results below."
      : immediate ? "Now try reloading first and compare." : "Now try Play without reloading and compare.";
    observation.textContent = `${feedback} ${nextStep}`;
    results[button.dataset.trial].textContent = immediate
      ? "Without reload: WRONG — 1 push won on the old board, credited to Harbor."
      : "After reload: expected result — 1 push on Harbor left 2 more. This route hides the bug.";
    takeaway.hidden = tried.size !== 2;
    for (const trial of trials.querySelectorAll("[data-trial]")) {
      trial.setAttribute("aria-pressed", String(trial === button));
    }
  });
  reset.addEventListener("click", () => {
    tried.clear();
    board.className = "grid-row stale";
    board.setAttribute("aria-label", "Open tab before a move: previous board, player in square 3, box in square 4, goal in square 5; one rightward push to win");
    state.textContent = "Previous board still active · 1 push to win";
    caption.textContent = "The title changed. The active board did not.";
    observation.textContent = "Both trials reset to the same moment after Save. Correct Harbor is saved; the original tab still has the previous board. Try either route again.";
    results.now.textContent = "Without reload: not tried yet.";
    results.reload.textContent = "After reload: not tried yet.";
    takeaway.hidden = true;
    for (const button of trials.querySelectorAll("[data-trial]")) {
      button.setAttribute("aria-pressed", "false");
    }
  });
}

const lessonLinks = [...document.querySelectorAll(".lesson-nav a")];
const lessonTargets = lessonLinks.map(link => document.querySelector(link.hash));
function updateLesson() {
  const current = lessonTargets.filter(lesson => lesson && lesson.getBoundingClientRect().top <= innerHeight / 3).pop();
  lessonLinks.forEach((link, index) => {
    if (lessonTargets[index] === current) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  });
}
window.addEventListener("scroll", updateLesson, { passive: true });
updateLesson();
