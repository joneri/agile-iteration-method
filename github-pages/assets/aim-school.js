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
    button: "A button can work even if the picture is blank. What should the guest be able to read?",
    journey: "Yes. You can open the picture on a phone and check all four details. That gives the agent a clear test.",
  },
  plan: {
    preview: "The preview looks right, but the file could still contain the original time. Which check would catch that?",
    file: "Yes. Opening the second picture tells you whether the change actually reaches your guests.",
  },
  authority: {
    expand: "Collecting addresses and paying for email both need your decision. Which action fits the current agreement?",
    correct: "Yes. You already asked for an accurate picture. The agent can fix it within the agreed limits.",
  },
  review: {
    repeat: "Lily’s short name fits easily. A reviewer following the same clicks might never discover a missing surname.",
    challenge: "Yes. A fresh visitor might try a long name or accented letters. Ask what they actually saw in the file.",
  },
  acceptance: {
    accept: "The picture still sends guests to the party an hour early. The passing tests missed a problem.",
    correct: "Yes. The agent can repeat your steps, fix the problem and show you a new picture to check before you decide.",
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

// The exercise has no access to the visitor’s form or its download.
const trials = document.querySelector("#trials");
const action = trials.querySelector("#trial-action");
const reset = trials.querySelector("#reset-trial");
const guest = trials.querySelector("#guest-card");
const steps = [
  {
    label: "/aim reflect",
    message: "Ask AIM to review past reports.",
  },
  {
    time: "18:00", label: "Fix it.",
    message: "AIM found a missed check in past reports. The editor says 19:00, but the invitation still says 18:00. Guests will arrive an hour early.",
  },
  {
    time: "19:00", label: "Move it to the park.",
    message: "Both times now match. AIM saved the lesson “Check what guests receive.” The next day, Lily wants to move the party.",
  },
  {
    time: "19:00", venue: "The park", label: "Checking…", automatic: true,
    message: "AIM remembered the time mix-up and checked the invitation. It still says Home!",
  },
  {
    time: "19:00", venue: "The park", guestVenue: "The park", label: "Try again",
    message: "AIM caught “Home” and fixed it. Guests now see the park at 19:00. AIM checked both details without a reminder.",
  },
];
let step = 0;
let correction;
function showTrial(index) {
  clearTimeout(correction);
  step = index;
  const { time, venue, guestVenue, label, message, automatic } = steps[index];
  const editorTime = trials.querySelector("#editor-time").textContent;
  trials.querySelector("#editor-place").textContent = venue ?? "Home";
  guest.classList.toggle("pending", !time);
  guest.querySelector("span").textContent = time ? "Lily’s birthday" : "Invitation";
  guest.querySelector("strong").textContent = time ?? "—";
  trials.querySelector("#guest-place").textContent = time ? guestVenue ?? "Home" : "";
  const checks = trials.querySelector("#trial-checks");
  checks.hidden = !time;
  checks.querySelector("#place-check").hidden = !venue;
  for (const [field, actual, expected] of [
    ["editor", editorTime, "19:00"],
    ["picture", time, "19:00"],
    ["place", trials.querySelector("#guest-place").textContent, venue],
  ]) {
    const result = checks.querySelector(`#${field}-result`);
    result.textContent = !time || !expected ? "" : actual === expected ? "Pass" : "Fail";
    result.classList.toggle("failed", result.textContent === "Fail");
  }
  trials.querySelector("#observation").textContent = message;
  action.textContent = label;
  action.setAttribute("aria-disabled", String(Boolean(automatic)));
  reset.hidden = index === 0 || index === steps.length - 1;
  if (automatic) correction = setTimeout(() => showTrial(index + 1), 3500);
}
action.addEventListener("click", () => {
  if (!steps[step].automatic) showTrial((step + 1) % steps.length);
});
reset.addEventListener("click", () => {
  showTrial(0);
  action.focus();
});
document.querySelector("#replay-trial").addEventListener("click", () => showTrial(0));
showTrial(0);
trials.hidden = false;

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

// Draw into the canvas that will become the PNG. Preview and file share one layout.
const bodyFace = '800 SIZEpx "DM Sans", sans-serif';
const nameFace = '700 SIZEpx Barlow, sans-serif';

// Preserve whole words and stop at a readable size. Never clip a pasted address.
function fitLines(context, text, face, width, maxLines, maxSize, minSize) {
  if (text.length > 200) return null;
  const words = text.split(/\s+/);
  nextSize: for (let size = maxSize; size >= minSize; size -= 2) {
    context.font = face.replace("SIZE", size);
    const lines = [];
    let line = "";
    for (const word of words) {
      const next = line ? line + " " + word : word;
      if (context.measureText(next).width <= width) {
        line = next;
      } else {
        lines.push(line);
        line = word;
        if (lines.length >= maxLines || context.measureText(word).width > width) continue nextSize;
      }
    }
    return { lines: [...lines, line], size };
  }
  return null;
}

const palettes = {
  blue: { paper: "#134dd6", shade: "#092995", accent: "#ffcb48", pop: "#ff8195", light: "#83e5ed" },
  berry: { paper: "#a21960", shade: "#680d46", accent: "#ffda65", pop: "#ff8e77", light: "#c5c6ff" },
  mint: { paper: "#006658", shade: "#004337", accent: "#a5fad4", pop: "#ff936d", light: "#ffdf74" },
};

function drawInvitation(canvas, { person, date, place, time, colour }) {
  const c = canvas.getContext("2d");
  const { paper, shade, accent, pop, light } = palettes[colour];
  const cream = "#fff8e7";
  const name = person ? person + "’s" : "";
  const layout = {
    person: fitLines(c, name, nameFace, 1020, 1, 230, 160)
      || fitLines(c, name, nameFace, 1020, 2, 112, 52),
    place: fitLines(c, place, bodyFace, 890, 3, 54, 42),
    date: fitLines(c, date, bodyFace, 876, 1, 62, 42),
  };
  function box(x, y, w, h, radius, fill) {
    c.fillStyle = fill;
    c.beginPath();
    c.roundRect(x, y, w, h, radius);
    c.fill();
  }
  function oval(x, y, w, h, fill) {
    c.fillStyle = fill;
    c.beginPath();
    c.ellipse(x, y, w, h, 0, 0, Math.PI * 2);
    c.fill();
  }
  function sparkle(x, y, r, colour) {
    c.save();
    c.translate(x, y);
    c.fillStyle = colour;
    c.beginPath();
    c.moveTo(0, -r);
    for (let i = 0; i < 4; i++) {
      c.quadraticCurveTo(r * .13, -r * .13, r, 0);
      c.rotate(Math.PI / 2);
    }
    c.fill();
    c.restore();
  }
  function balloon(x, y, angle, fill) {
    c.save();
    c.translate(x, y);
    c.rotate(angle);
    c.strokeStyle = cream;
    c.lineWidth = 5;
    c.beginPath();
    c.moveTo(0, 167);
    c.bezierCurveTo(55, 274, -90, 271, -26, 400);
    c.stroke();
    c.fillStyle = fill;
    c.beginPath();
    c.moveTo(0, 157);
    c.bezierCurveTo(-150, 103, -195, -165, 0, -165);
    c.bezierCurveTo(195, -165, 150, 103, 0, 157);
    c.lineTo(17, 179);
    c.lineTo(-17, 179);
    c.fill();
    c.rotate(.52);
    oval(-87, -37, 13, 45, "#ffffffaa");
    oval(-86, 24, 10, 10, "#ffffffaa");
    c.restore();
  }
  function label(text, y, size, width, fill, face = bodyFace) {
    c.font = face.replace("SIZE", size);
    const measured = c.measureText(text).width;
    if (measured > width) c.font = face.replace("SIZE", Math.floor(size * width / measured));
    c.fillStyle = fill;
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText(text, 600, y, width);
  }
  c.fillStyle = paper;
  c.fillRect(0, 0, canvas.width, canvas.height);
  const confetti = [pop, light, cream, accent];
  for (let i = 0; i < 74; i++) {
    const x = (97 + i * 367) % 1200;
    const y = (32 + i * 173) % 1440;
    if (x > 64 && x < 1136 && y > 320 && y < 1380) continue;
    if (x > 335 && x < 865 && y > 65 && y < 355) continue;
    c.save();
    c.translate(x, y);
    c.rotate(i * 2.4);
    box(-6, -15, 13, 31, 4, confetti[i % 4]);
    c.restore();
  }
  balloon(90, 139, .34, pop);
  balloon(1104, 176, -.32, accent);
  sparkle(290, 213, 51, accent);
  sparkle(881, 111, 32, cream);
  sparkle(944, 267, 42, light);
  // A three-candle cake, centred above the lettering.
  for (const x of [540, 600, 660]) {
    box(x - 9, 146, 18, 83, 4, light);
    oval(x, 118, 12, 23, accent);
  }
  box(477, 221, 246, 94, 18, pop);
  box(477, 210, 246, 39, 20, cream);
  for (let x = 499; x <= 710; x += 50) oval(x, 245, 20, 17, cream);
  box(449, 306, 302, 15, 8, accent);
  label("Y O U ’ R E   I N V I T E D", 401, 40, 750, cream);
  if (layout.person) {
    const { lines, size } = layout.person;
    lines.forEach((line, i) => label(line, lines.length === 1 ? 570 : 515 + 122 * i,
      size, 1020, cream, nameFace));
  }
  label("Birthday!", 803, 196, 908, accent, "italic bold SIZEpx Georgia, serif");
  sparkle(112, 791, 54, light);
  sparkle(1090, 771, 44, pop);
  const extra = (layout.place?.lines.length || 1) - 1;
  box(103, 991 - 18 * extra, 994, 352 + 44 * extra, 36, shade);
  box(103, 975 - 18 * extra, 994, 352 + 44 * extra, 36, cream);
  for (const x of [102, 1098]) oval(x, 1151, 26, 26, paper);
  if (layout.date) label(date, 1047 - 24 * extra, layout.date.size, 876, shade);
  label(time, 1151 - 27 * extra, 112 - extra * 5, 820, paper);
  if (layout.place) {
    const { lines, size } = layout.place;
    lines.forEach((line, i) => label(line, 1253 - 33 * extra + i * (size + 5), size, 890, shade));
  }
  return layout;
}

const form = document.querySelector("#card-form");
const invitation = document.querySelector("#invitation");
const summary = document.querySelector("#your-details");
const tryName = document.querySelector("#try-name");
const example = document.querySelector("#review-example");
const error = document.querySelector("#card-error");
const fields = { person: "name", date: "date", place: "location" };
const downloadStatuses = document.querySelectorAll(".download-status");
function renderCard() {
  const card = Object.fromEntries(new FormData(form));
  for (const key of Object.keys(fields)) card[key] = card[key].trim().replace(/\s+/g, " ");
  const layout = drawInvitation(invitation, card);
  const warnings = [];
  for (const [key, field] of Object.entries(fields)) {
    const warning = layout[key] ? "" : "Shorten the " + field + " so it fits on the card.";
    form.elements[key].setCustomValidity(warning);
    if (warning) warnings.push(warning);
  }
  error.textContent = warnings.join(" ");
  const description = [card.person, card.date, card.time, card.place].join(" · ");
  const details = error.textContent || description;
  invitation.setAttribute("aria-label", "Birthday invitation · " + details);
  summary.textContent = details;
}
function renderExample() {
  if (!example.hidden) drawInvitation(example.querySelector("canvas"), {
    person: "Alexandra Fernández Lindström", date: "Saturday, 18 July",
    time: "19:00", place: "Rose Garden, London", colour: "berry",
  });
}
form.addEventListener("input", () => {
  for (const status of downloadStatuses) status.textContent = "";
  renderCard();
});
form.addEventListener("submit", event => {
  event.preventDefault();
  renderCard();
  if (!form.reportValidity()) return;
  const link = document.createElement("a");
  link.download = "birthday-invitation.png";
  link.href = invitation.toDataURL("image/png");
  link.click();
  const section = event.submitter?.closest(".final-card") || form;
  section.querySelector(".download-status").textContent =
    "PNG ready. Open the newest birthday invitation in your browser’s downloads.";
});
tryName.addEventListener("click", () => {
  example.hidden = !example.hidden;
  tryName.setAttribute("aria-expanded", String(!example.hidden));
  tryName.textContent = example.hidden ? "Try the longer name" : "Hide the example";
  renderExample();
});
renderCard();
for (const element of [form, invitation.parentElement, tryName.parentElement, summary.parentElement]) {
  element.hidden = false;
}
document.fonts.ready.then(() => {
  renderCard();
  renderExample();
});

// The exercise is local. A real start also needs fresh usage and commitments.
const editCost = document.querySelector("#edit-cost");
if (editCost) {
  const lab = document.querySelector("#budget-lab");
  const updateBudget = () => {
    const spent = 10 + editCost.valueAsNumber;
    const free = 100 - spent - 30 - 5;
    lab.querySelector("#spent-edit").textContent = editCost.value;
    lab.querySelector("#spent-total").textContent = spent;
    lab.querySelector("#budget-left").textContent = free;
    lab.style.setProperty("--spent", spent + "%");
    lab.querySelector("#budget-answer").textContent = free >= 10
      ? "Yes. A 10-credit test of long names fits. That leaves " + (free - 10) + " credits for other work."
      : "Wait. The test needs 10 credits. Only " + free + " remain for other work. The review still has 30.";
  };
  editCost.addEventListener("input", updateBudget);
  updateBudget();
  lab.querySelector("#budget-controls").hidden = false;
}
