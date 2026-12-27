"use strict";

const installTabs = Array.from(document.querySelectorAll('.install-tabs [role="tab"]'));
const feedback = document.getElementById("copy-feedback");
// New copy requests supersede older ones; install tab changes affect only install feedback.
let copyRevision = 0;
let installTabRevision = 0;

function selectInstallTab(selected) {
  installTabRevision += 1;
  installTabs.forEach((tab) => {
    const active = tab === selected;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
  });
  feedback.textContent = "";
}

installTabs.forEach((tab, index) => {
  const panel = document.getElementById(tab.getAttribute("aria-controls"));
  panel.setAttribute("role", "tabpanel");
  panel.tabIndex = 0;
  tab.addEventListener("click", () => selectInstallTab(tab));
  tab.addEventListener("keydown", (event) => {
    const targets = {
      ArrowRight: (index + 1) % installTabs.length,
      ArrowLeft: (index + installTabs.length - 1) % installTabs.length,
      Home: 0,
      End: installTabs.length - 1,
    };
    if (!(event.key in targets)) return;
    event.preventDefault();
    const target = installTabs[targets[event.key]];
    selectInstallTab(target);
    target.focus();
  });
});

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.hidden = false;
  button.addEventListener("click", async () => {
    const revision = ++copyRevision;
    const command = document.getElementById(button.dataset.copy);
    const currentFeedback = document.getElementById(button.dataset.feedback || "copy-feedback");
    const tabRevision = installTabRevision;
    const isCurrent = () => revision === copyRevision
      && (currentFeedback !== feedback || tabRevision === installTabRevision);
    const destination = button.dataset.destination === "agent"
      ? "your coding agent’s chat" : "your project’s terminal";
    document.querySelectorAll("#copy-feedback, #prompt-status").forEach(element => { element.textContent = ""; });
    try {
      await navigator.clipboard.writeText(command.textContent);
      if (isCurrent()) {
        currentFeedback.textContent = `Copied. Paste into ${destination}.`;
      }
    } catch (_error) {
      if (!isCurrent()) return;
      const range = document.createRange();
      range.selectNodeContents(command);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      currentFeedback.textContent = "Text selected. Use your keyboard or browser menu to copy it.";
    }
  });
});

document.querySelector(".install-panel").classList.add("is-enhanced");
document.querySelector(".install-tabs").hidden = false;
selectInstallTab(installTabs[0]);

const film = document.getElementById("launch-film");
const cover = document.querySelector("#film .play");
const chapters = document.querySelector(".chapters");
const jumps = [...chapters.querySelectorAll("button")];
const filmStatus = document.getElementById("film-status") || document.createElement("div");
const filmAction = document.getElementById("film-action") || document.createElement("span");
const playLabel = cover.getAttribute("aria-label");
let attempt = 0;
let requestedTime = 0;
let retry = null;
const fallback = film.querySelector("source:last-of-type");
let startTimer;
let frameRequest;
let downloading = false;
let localCopy;

// Opt-in, local readout for troubleshooting on devices without Web Inspector.
let showFilmCheck;
if (new URLSearchParams(location.search).has("filmcheck")) {
  const details = document.createElement("small");
  filmStatus.after(details);
  let state = "Ready";
  showFilmCheck = (next) => {
    if (next) state = next;
    const source = localCopy ? "720p local" : film.currentSrc === fallback?.src ? "720p" : "1080p";
    const code = film.error ? ` · error ${film.error.code}` : "";
    details.textContent = `Film check · ${source} · ${state} · ${film.currentTime.toFixed(1)} s · R${film.readyState} N${film.networkState}${code}`;
  };
  showFilmCheck();
  film.addEventListener("loadedmetadata", () => showFilmCheck("Metadata loaded"));
  film.addEventListener("waiting", () => showFilmCheck("Waiting"));
  film.addEventListener("pause", () => { if (!retry && film.paused) showFilmCheck("Paused"); });
  film.addEventListener("ended", () => showFilmCheck("Ended"));
}

function stopWatchingStart() {
  clearTimeout(startTimer);
  if (frameRequest != null) film.cancelVideoFrameCallback(frameRequest);
  frameRequest = undefined;
}

// A resolved play() can still leave Safari at 0:00. Check for actual progress
// and allow the smaller source its own startup window on slow connections.
function watchStart(current, seconds) {
  // Safari's clock may advance briefly before decoding stops. A changing
  // presentation timestamp confirms that two frames actually reached the screen.
  let firstFrame;
  function observeFrame(_, {mediaTime}) {
    if (current !== attempt) return;
    if (firstFrame != null && mediaTime > firstFrame) {
      stopWatchingStart();
      return;
    }
    firstFrame = mediaTime;
    frameRequest = film.requestVideoFrameCallback(observeFrame);
  }
  frameRequest = film.requestVideoFrameCallback?.(observeFrame);
  const onBackup = film.hasAttribute("src") || film.currentSrc === fallback?.src;
  startTimer = setTimeout(() => {
    if (current !== attempt) return;
    stopWatchingStart();
    if (film.paused || film.ended || document.hidden) return;
    if (film.currentTime > seconds + 0.25) return;
    if (!onBackup && fallback) {
      if (film.currentSrc === fallback.src) watchStart(current, seconds);
      else playChapter(seconds, fallback.src);
    } else {
      if (localCopy) openOriginal("Start timed out");
      else offerRetry("Start timed out");
    }
  }, onBackup ? 15000 : 6000);
}

function offerRetry(reason) {
  if (retry) return;
  attempt++;
  stopWatchingStart();
  showFilmCheck?.(reason);
  film.pause();
  retry = reason === "NotAllowedError" ? "blocked" : "reload";
  requestedTime = film.currentTime || requestedTime;
  filmStatus.textContent = retry === "blocked"
    ? "Playback was blocked. Press Try again to start the film."
    : "The film couldn’t load. Check your connection and try again.";
  filmAction.textContent = "Try again";
  cover.setAttribute("aria-label", "Try playing the AIM 5 film again");
  cover.hidden = false;
  if (document.activeElement === film) cover.focus({preventScroll: true});
}

// Opening the original as a document lets Safari use its standalone player.
// Leave a usable page in history if the user goes back or navigation is blocked.
function openOriginal(reason) {
  if (retry) return;
  offerRetry(reason);
  const original = new URL(film.querySelector("source").src);
  if (requestedTime > 0) original.hash = "t=" + Math.floor(requestedTime);
  const link = document.createElement("a");
  link.href = original.href;
  link.textContent = "Open the original film";
  filmStatus.replaceChildren(link);
  if (!document.hidden) location.assign(original.href);
}

// Both native sources can fail on the same byte-range request. Only then,
// after a tap, try one ordinary GET of the smaller file in the same player.
async function loadLocalCopy() {
  if (!attempt || retry || downloading || localCopy || !fallback) return;
  downloading = true;
  ++attempt;
  stopWatchingStart();
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 75000);
  filmAction.textContent = "Loading…";
  cover.disabled = true;
  cover.hidden = false;
  filmStatus.textContent = "Loading a 21 MB copy to play here…";
  showFilmCheck?.("Downloading");
  let failure;
  try {
    const url = new URL(fallback.src);
    url.searchParams.set("inline", "1");
    const response = await fetch(url, {
      mode: "same-origin", cache: "no-store", signal: controller.signal
    });
    if (response.status !== 200) throw new Error(`HTTP ${response.status}`);
    const file = await response.blob();
    // A login or error page may return 200. Both Cut 05 exports start with an MP4 ftyp box.
    if (await file.slice(4, 8).text() !== "ftyp") throw new Error("Invalid MP4");
    localCopy = URL.createObjectURL(file.slice(0, file.size, "video/mp4"));
  } catch (error) {
    failure = controller.signal.aborted ? "Download timed out" : error.message;
  } finally {
    clearTimeout(timeout);
    downloading = false;
    cover.disabled = false;
  }
  if (!localCopy) return openOriginal(failure);
  filmAction.textContent = "Watch the film";
  playChapter(requestedTime, localCopy);
}

// Safari may exhaust its source list without rejecting the play promise.
fallback?.addEventListener("error", loadLocalCopy);
film.addEventListener("error", () => {
  if (downloading) return;
  if (localCopy) return openOriginal("MediaError");
  if (fallback && (film.src === fallback.src || film.error?.code === 4)) {
    loadLocalCopy();
  } else {
    offerRetry("MediaError");
  }
});

function playChapter(seconds, source) {
  if (downloading) {
    requestedTime = seconds;
    return;
  }
  stopWatchingStart();
  const current = ++attempt;
  requestedTime = seconds;
  const previousFailure = retry;
  if (previousFailure) {
    retry = null;
    if (previousFailure === "reload") {
      film.removeAttribute("src");
      if (localCopy) URL.revokeObjectURL(localCopy);
      localCopy = undefined;
      film.load();
    }
    filmAction.textContent = "Watch the film";
    cover.setAttribute("aria-label", playLabel);
  }
  filmStatus.textContent = "";
  cover.hidden = true;
  if (source) film.src = source;
  showFilmCheck?.("Play requested");
  if (seconds !== 0 || film.currentTime !== 0) film.currentTime = seconds;
  watchStart(current, seconds);
  film.play().catch(error => {
    if (current !== attempt) return;
    if (error.name === "AbortError" && film.paused && !film.error) return;
    stopWatchingStart();
    if (localCopy) return openOriginal(error.name);
    if (error.name === "NotSupportedError" && fallback) {
      loadLocalCopy();
      return;
    }
    if (previousFailure === "blocked" && error.name === "NotAllowedError") {
      filmStatus.textContent = "Press Play in the video controls to start the film.";
      return;
    }
    offerRetry(error.name);
  });
}
cover.hidden = false;
chapters.hidden = false;
cover.addEventListener("click", () => {
  playChapter(retry ? requestedTime : 0);
  film.focus({preventScroll: true});
});
jumps.forEach(button => button.addEventListener("click", () => playChapter(Number(button.dataset.time))));
film.addEventListener("pause", () => {
  if (film.paused) stopWatchingStart();
});
film.addEventListener("playing", () => {
  if (retry) return;
  showFilmCheck?.("Playing");
  filmStatus.textContent = "";
  cover.hidden = true;
});
film.addEventListener("ended", () => {
  cover.hidden = false;
  jumps.forEach(button => button.removeAttribute("aria-current"));
});
film.addEventListener("timeupdate", () => {
  if (film.ended) return;
  showFilmCheck?.();
  const active = jumps.filter(button => Number(button.dataset.time) <= film.currentTime).pop();
  jumps.forEach(button => {
    if (button === active) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  });
});

// Keep native controls available without JavaScript and after the first play request.
function setupClip(videoId, buttonId, statusId) {
  const video = document.getElementById(videoId);
  const button = document.getElementById(buttonId);
  const status = document.getElementById(statusId);
  video.controls = false;
  button.hidden = false;
  function showLoadError() {
    status.textContent = "The video could not load. Read the film description or refresh the page to try again.";
  }
  // With a nested source, a failed download can leave play() pending.
  video.querySelector("source").addEventListener("error", showLoadError);
  video.addEventListener("error", showLoadError);
  button.addEventListener("click", () => {
    button.hidden = true;
    video.controls = true;
    video.focus({preventScroll: true});
    video.play().catch(error => {
      if (error.name === "AbortError") return;
      if (error.name === "NotAllowedError") {
        status.textContent = "Press Play in the video controls to start the video.";
      } else {
        showLoadError();
      }
    });
  });
  video.addEventListener("play", () => { status.textContent = ""; });
  return video;
}

const clips = [
  film,
  setupClip("aimedit-trailer", "play-aimedit", "trailer-status"),
  setupClip("aim-reflect", "play-reflect", "reflect-status"),
];
clips.forEach(current => current.addEventListener("play", () => {
  clips.forEach(other => { if (other !== current && !other.paused) other.pause(); });
}));

function setupNews(news) {
  const cards = [...news.querySelectorAll(".news-card")];
  if (cards.length < 2) return;
  const controls = news.querySelector(".news-controls");
  const toggle = controls.querySelector(".news-toggle");
  const stack = news.querySelector(".news-stack");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let current = 0;
  let playing = !reduced.matches;
  let hovering = false;
  let timer;
  let reveal;

  function schedule() {
    clearTimeout(timer);
    if (playing && !hovering && !document.hidden) {
      timer = setTimeout(() => show((current + 1) % cards.length), 8000);
    }
  }

  function play(enabled) {
    playing = enabled;
    toggle.classList.toggle("paused", !playing);
    toggle.title = playing ? "Pause rotation" : "Start rotation";
    toggle.setAttribute("aria-label", toggle.title);
    schedule();
  }

  function show(index) {
    if (index === current) return;
    reveal?.cancel();
    const previous = cards[current];
    previous.inert = true;
    previous.setAttribute("aria-hidden", "true");
    picks[current].removeAttribute("aria-current");
    current = index;
    cards[current].inert = false;
    cards[current].removeAttribute("aria-hidden");
    picks[current].setAttribute("aria-current", "true");
    // The next card stays in place beneath the departing one.
    if (!reduced.matches) {
      reveal = previous.animate([
        { visibility: "visible", zIndex: 1, transform: "translateY(0)" },
        { visibility: "visible", zIndex: 1, transform: "translateY(-100%)" },
      ], { duration: 520, easing: "cubic-bezier(.65,0,.25,1)" });
      // Never let a tap pass through the departing link to the covered story.
      stack.style.pointerEvents = "none";
      reveal.onfinish = reveal.oncancel = event => {
        if (event.target === reveal) stack.style.pointerEvents = "";
      };
    }
    schedule();
  }

  const picks = cards.map((card, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "news-pick";
    button.title = card.querySelector(".benchmark-headline").textContent;
    button.setAttribute("aria-label", `${index + 1} of ${cards.length} · ${button.title}`);
    if (index === current) button.setAttribute("aria-current", "true");
    button.addEventListener("click", () => {
      play(false);
      show(index);
    });
    button.addEventListener("keydown", event => {
      const keys = {
        ArrowLeft: (index + cards.length - 1) % cards.length,
        ArrowRight: (index + 1) % cards.length,
        Home: 0, End: cards.length - 1,
      };
      if (!Object.hasOwn(keys, event.key)) return;
      event.preventDefault();
      const next = picks[keys[event.key]];
      next.focus();
      next.click();
    });
    controls.append(button);
    return button;
  });
  news.setAttribute("aria-roledescription", "carousel");
  controls.hidden = false;
  toggle.addEventListener("click", () => {
    hovering = false;
    play(!playing);
  });
  news.addEventListener("focusin", event => {
    if (event.target.closest(".news-card")) reveal?.cancel();
    if (event.target !== toggle || toggle.matches(":focus-visible")) play(false);
  });
  news.addEventListener("mouseenter", () => { hovering = true; schedule(); });
  news.addEventListener("mouseleave", () => { hovering = false; schedule(); });
  document.addEventListener("visibilitychange", schedule);
  reduced.addEventListener("change", () => {
    reveal?.cancel();
    play(false);
  });
  play(playing);
}

document.querySelectorAll(".benchmark-news").forEach(setupNews);
