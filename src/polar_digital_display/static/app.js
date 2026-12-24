(function () {
  "use strict";

  const track = document.getElementById("track");
  const screens = Array.from(document.querySelectorAll(".screen"));
  let current = 0; // index into `screens`, in page order

  track.style.width = `${screens.length * 100}%`;
  screens.forEach((screen) => {
    screen.style.width = `${100 / screens.length}%`;
  });

  function showScreen(index) {
    current = index;
    track.style.transform = `translateX(-${current * (100 / screens.length)}%)`;
  }

  // Swipe detection -- same thresholds/shape as the project's old pure-Python
  // gestures.classify_swipe, reimplemented client-side since swipe needs to be
  // instant (no server round-trip).
  const MIN_DISTANCE = 60;
  const MAX_DURATION_MS = 800;
  const MAX_VERTICAL_RATIO = 0.5;

  let startX = 0;
  let startY = 0;
  let startT = 0;

  function handleDragStart(x, y) {
    startX = x;
    startY = y;
    startT = Date.now();
  }

  function handleDragEnd(x, y) {
    const dx = x - startX;
    const dy = y - startY;
    const dt = Date.now() - startT;
    if (dt <= 0 || dt > MAX_DURATION_MS) return;
    if (Math.abs(dx) < MIN_DISTANCE) return;
    if (Math.abs(dy) > Math.abs(dx) * MAX_VERTICAL_RATIO) return;
    if (dx < 0 && current < screens.length - 1) showScreen(current + 1);
    else if (dx > 0 && current > 0) showScreen(current - 1);
    else return;
    scheduleRotation();
  }

  document.addEventListener(
    "touchstart",
    (e) => {
      const t = e.changedTouches[0];
      handleDragStart(t.clientX, t.clientY);
    },
    { passive: true }
  );

  document.addEventListener(
    "touchend",
    (e) => {
      const t = e.changedTouches[0];
      handleDragEnd(t.clientX, t.clientY);
    },
    { passive: true }
  );

  // Mouse-drag support, for testing on a desktop browser without touch.
  let mouseDown = false;
  document.addEventListener("mousedown", (e) => {
    mouseDown = true;
    handleDragStart(e.clientX, e.clientY);
  });
  document.addEventListener("mouseup", (e) => {
    if (!mouseDown) return;
    mouseDown = false;
    handleDragEnd(e.clientX, e.clientY);
  });

  function formatClock() {
    const now = new Date();
    const datePart = now.toLocaleDateString("en-US", {
      weekday: "short",
      month: "short",
      day: "2-digit",
    });
    let hours = now.getHours();
    const ampm = hours >= 12 ? "PM" : "AM";
    hours = hours % 12 || 12;
    const minutes = String(now.getMinutes()).padStart(2, "0");
    return `${datePart} · ${hours}:${minutes} ${ampm}`;
  }

  function tickClock() {
    document.getElementById("clock").textContent = formatClock();
  }

  function applyTraining(t) {
    if (!t) return;
    document.getElementById("season-week").textContent = [
      t.period_label || t.season_name,
      t.week_label,
    ]
      .filter(Boolean)
      .join("  —  ");

    const planMessageEl = document.getElementById("plan-message");
    const bodyEl = document.getElementById("training-body");

    planMessageEl.hidden = t.is_active;
    planMessageEl.textContent = t.plan_message;
    bodyEl.hidden = !t.is_active;
    if (!t.is_active) return;

    document.getElementById("done-label").textContent = t.done_label;
    document.getElementById("target-label").textContent = t.target_label
      ? `/ ${t.target_label}`
      : "";
    document.getElementById("bar-fill").style.width = `${t.fill_fraction * 100}%`;

    const remainingEl = document.getElementById("remaining-label");
    remainingEl.classList.toggle("reward", Boolean(t.goal_met));
    remainingEl.textContent = t.goal_met ? "GOAL MET" : `${t.remaining_label} left`;
    document.getElementById("days-left-label").textContent = t.days_left_label;

    const tag = document.getElementById("status-tag");
    tag.hidden = !t.status_label;
    tag.textContent = t.status_label;
    const themeEl = document.getElementById("theme-label");
    themeEl.hidden = !t.theme_label;
    themeEl.textContent = t.theme_label;
    document.getElementById("coaching-headline").textContent = t.coaching_headline;
    document.getElementById("coaching-body").textContent = t.coaching_body;
  }

  function applyActivity(a) {
    if (!a) return;
    document.getElementById("activity-body").hidden = false;

    const daysEl = document.getElementById("activity-days");
    daysEl.innerHTML = "";
    a.days.forEach((day) => {
      const dayEl = document.createElement("div");
      dayEl.className = day.is_today ? "activity-day today" : "activity-day";
      const labelEl = document.createElement("span");
      labelEl.textContent = day.label;
      const scoreEl = document.createElement("span");
      scoreEl.className = day.has_score ? "activity-day-score filled" : "activity-day-score";
      scoreEl.textContent = day.score_label;
      dayEl.append(labelEl, scoreEl);
      daysEl.appendChild(dayEl);
    });

    const totalEl = document.getElementById("activity-total");
    totalEl.textContent = a.total_label;
    totalEl.classList.toggle("reward", a.goal_met);

    const fill = document.getElementById("activity-ring-fill");
    // A zero-length dash can still paint a dot at the start, so hide it outright.
    fill.style.visibility = a.fill_fraction > 0 ? "visible" : "hidden";
    fill.style.strokeDasharray = `${a.fill_fraction * 100} 100`;
  }

  // A position-dot row is a fine idiom at a handful of items (4 goals) and
  // pure noise at dozens (37 learning records) -- past this many, the text
  // position label above it already says the same thing more legibly.
  const MAX_DOTS = 8;

  function renderDots(rowId, count, activeIndex) {
    const dotsRow = document.getElementById(rowId);
    dotsRow.innerHTML = "";
    if (count > 1 && count <= MAX_DOTS) {
      for (let i = 0; i < count; i++) {
        const dot = document.createElement("span");
        dot.className = i === activeIndex ? "dot active" : "dot";
        dotsRow.appendChild(dot);
      }
    }
  }

  function applyGoal(g) {
    if (!g) return;
    document.getElementById("goal-position").textContent = g.goal_position_label;

    document.getElementById("goal-title").textContent = g.has_goal
      ? g.title
      : "No goals in progress";

    const whyEl = document.getElementById("goal-why");
    const whyPrefixEl = document.getElementById("goal-why-prefix");
    const whyTextEl = document.getElementById("goal-why-text");
    whyEl.hidden = !g.has_goal;
    if (g.has_goal) {
      const hasWhy = Boolean(g.why_label);
      whyPrefixEl.hidden = !hasWhy;
      whyTextEl.textContent = hasWhy ? g.why_label : "Why does this goal matter to you?";
      whyEl.classList.toggle("placeholder", !hasWhy);
    }

    const statsRow = document.getElementById("goal-stats-row");
    statsRow.hidden = !g.has_goal;
    if (g.has_goal) {
      const checkInEl = document.getElementById("goal-last-check-in");
      checkInEl.textContent = g.has_update ? g.last_check_in_label : "No check-ins yet";
      checkInEl.classList.toggle("stale", Boolean(g.check_in_needs_attention));

      const encouragementEl = document.getElementById("goal-check-in-encouragement");
      encouragementEl.hidden = !g.check_in_encouragement_label;
      encouragementEl.textContent = g.check_in_encouragement_label;

      document.getElementById("goal-estimated-completion").textContent =
        g.estimated_completion_label;
    }

    document.getElementById("next-goal-btn").disabled = !g.has_goal;
    renderDots("goal-dots", g.goal_count, g.goal_index);
  }

  function applyLearning(l) {
    if (!l) return;
    document.getElementById("learning-position").textContent = l.learning_position_label;

    const categoryTag = document.getElementById("learning-category-tag");
    categoryTag.hidden = !l.has_learning || !l.category_label;
    categoryTag.textContent = l.category_label;

    document.getElementById("learning-title").textContent = l.has_learning
      ? l.title
      : "No learning records yet";

    const dateRow = document.getElementById("learning-date-row");
    const hasDate = l.has_learning && Boolean(l.date_label);
    dateRow.hidden = !hasDate;
    document.getElementById("learning-date").textContent = hasDate ? `SET ${l.date_label}` : "";

    const nowWhatBlock = document.getElementById("learning-nowwhat-block");
    const hasNowWhat = l.has_learning && Boolean(l.has_now_what);
    nowWhatBlock.hidden = !hasNowWhat;
    document.getElementById("learning-nowwhat").textContent = l.now_what_label;

    document.getElementById("next-learning-btn").disabled = !l.has_learning;
    renderDots("learning-dots", l.learning_count, l.learning_index);
  }

  async function refreshState() {
    try {
      const res = await fetch("/api/state");
      if (!res.ok && res.status !== 503) return;
      const data = await res.json();
      applyTraining(data.training);
      applyActivity(data.activity);
      applyGoal(data.goal);
      applyLearning(data.learning);
    } catch (err) {
      console.error("refresh failed", err);
    }
  }

  async function advanceGoal() {
    try {
      const res = await fetch("/api/goal/next", { method: "POST" });
      if (!res.ok) return;
      applyGoal(await res.json());
    } catch (err) {
      console.error("next goal failed", err);
    }
  }

  async function advanceLearning() {
    try {
      const res = await fetch("/api/learning/next", { method: "POST" });
      if (!res.ok) return;
      applyLearning(await res.json());
    } catch (err) {
      console.error("next learning record failed", err);
    }
  }

  document.getElementById("next-goal-btn").addEventListener("click", () => {
    advanceGoal();
    scheduleRotation();
  });

  document.getElementById("next-learning-btn").addEventListener("click", () => {
    advanceLearning();
    scheduleRotation();
  });

  // Automatic rotation: after `rotationMinutes` without a swipe or tap, move
  // on to the next screen -- slow enough to sit through a concentration
  // block, so the kiosk doesn't get stuck on one screen all day. Arriving at
  // the goal/learning screen this way also advances to a fresh goal/record
  // (a manual swipe doesn't, so swiping back and forth won't skip any).
  const ROTATION_STORAGE_KEY = "rotationEnabled";
  const rotationMinutes = parseFloat(document.body.dataset.rotationMinutes) || 0;
  const rotationToggle = document.getElementById("rotation-toggle");
  let rotationTimer = null;

  function loadRotationEnabled() {
    try {
      return localStorage.getItem(ROTATION_STORAGE_KEY) !== "false";
    } catch (err) {
      return true;
    }
  }

  function saveRotationEnabled(enabled) {
    try {
      localStorage.setItem(ROTATION_STORAGE_KEY, String(enabled));
    } catch (err) {
      // Storage unavailable -- the toggle still works until the next reload.
    }
  }

  let rotationEnabled = loadRotationEnabled();

  function scheduleRotation() {
    clearTimeout(rotationTimer);
    rotationTimer = null;
    if (!rotationEnabled || rotationMinutes <= 0) return;
    rotationTimer = setTimeout(rotate, rotationMinutes * 60 * 1000);
  }

  function rotate() {
    const next = (current + 1) % screens.length;
    showScreen(next);
    if (screens[next].id === "screen-goal") advanceGoal();
    else if (screens[next].id === "screen-learning") advanceLearning();
    scheduleRotation();
  }

  function renderRotationToggle() {
    rotationToggle.classList.toggle("off", !rotationEnabled);
    rotationToggle.setAttribute("aria-pressed", String(rotationEnabled));
    rotationToggle.title = rotationEnabled
      ? "Auto-rotate on -- tap to stop"
      : "Auto-rotate off -- tap to start";
  }

  // Keep taps on the toggle from also counting as the start/end of a swipe.
  ["touchstart", "touchend", "mousedown", "mouseup"].forEach((type) => {
    rotationToggle.addEventListener(type, (e) => e.stopPropagation());
  });

  rotationToggle.addEventListener("click", () => {
    rotationEnabled = !rotationEnabled;
    saveRotationEnabled(rotationEnabled);
    renderRotationToggle();
    scheduleRotation();
  });

  rotationToggle.hidden = rotationMinutes <= 0;
  renderRotationToggle();
  scheduleRotation();

  tickClock();
  setInterval(tickClock, 15000);
  refreshState();
  setInterval(refreshState, 30000);
})();
