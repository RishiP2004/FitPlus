// Workout page: live elapsed timer (PB-19) and a notes character counter (PB-25).
(function () {
  var el = document.getElementById("elapsed");
  if (el) {
    var started = new Date(el.dataset.started);
    var tick = function () {
      var s = Math.max(0, Math.floor((Date.now() - started.getTime()) / 1000));
      var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
      if (h >= 24) {  // left open for days: show "27 days 7 h" instead of "655:48:41"
        var d = Math.floor(h / 24);
        el.textContent = "open for " + d + (d === 1 ? " day " : " days ") + (h % 24) + " h";
        return;
      }
      el.textContent = (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(sec).padStart(2, "0") + " elapsed";
    };
    tick();
    setInterval(tick, 1000);
  }
  var notes = document.getElementById("notes-text");
  var count = document.getElementById("notes-count");
  if (notes && count) {
    var max = parseInt(notes.getAttribute("maxlength"), 10);
    var update = function () { count.textContent = notes.value.length + " / " + max; };
    notes.addEventListener("input", update);
    update();
  }
  // Keep the reps/weight a user is typing if the page reloads before they press "Add set".
  try {
    document.querySelectorAll("form.add-set").forEach(function (form) {
      var key = "fitplus:" + form.getAttribute("action");
      var saved = JSON.parse(sessionStorage.getItem(key) || "null");
      if (saved) {
        form.reps.value = saved.reps; form.weight.value = saved.weight;
      }
      form.addEventListener("input", function () {
        sessionStorage.setItem(key, JSON.stringify({ reps: form.reps.value, weight: form.weight.value }));
      });
      form.addEventListener("submit", function () { sessionStorage.removeItem(key); });
    });
  } catch (e) { /* storage unavailable: nothing to restore */ }
})();

// Rest timer between sets (PB-50). Starts when a set is added (the page reloads after the
// set is saved, so the start time is kept in sessionStorage), defaults to 90 s, can be
// changed for the next rest with the dropdown or for this rest with −15 / +15, and alerts
// when time is up with a message, a beep and a vibration where the device allows.
(function () {
  var box = document.getElementById("rest-timer");
  if (!box) return;
  var timeEl = document.getElementById("rest-time");
  var labelEl = document.getElementById("rest-label");
  var statusEl = document.getElementById("rest-status");
  var picker = document.getElementById("rest-default");
  var KEY_END = "fitplus:rest-end", KEY_DEFAULT = "fitplus:rest-default";
  var title = document.title, ticker = null, alerted = false;

  function load(kind, key) { try { return (kind === "local" ? localStorage : sessionStorage).getItem(key); } catch (e) { return null; } }
  function save(kind, key, v) { try { (kind === "local" ? localStorage : sessionStorage).setItem(key, v); } catch (e) {} }
  function drop(kind, key) { try { (kind === "local" ? localStorage : sessionStorage).removeItem(key); } catch (e) {} }

  var saved = parseInt(load("local", KEY_DEFAULT), 10);
  var seconds = isNaN(saved) ? parseInt(box.dataset.default, 10) : saved;
  if (picker) {
    picker.value = String(seconds);
    if (picker.value !== String(seconds)) { seconds = 90; picker.value = "90"; }
    picker.addEventListener("change", function () {
      seconds = parseInt(picker.value, 10);
      save("local", KEY_DEFAULT, String(seconds));
    });
  }

  function fmt(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); }

  function beep() {
    try {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      var ctx = new Ctx(), osc = ctx.createOscillator(), gain = ctx.createGain();
      osc.frequency.value = 880; gain.gain.value = 0.15;
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(); osc.stop(ctx.currentTime + 0.4);
    } catch (e) { /* sound not allowed: the on-screen alert still shows */ }
  }

  function render() {
    var end = parseInt(load("session", KEY_END), 10);
    if (isNaN(end)) { box.hidden = true; document.title = title; return; }
    box.hidden = false;
    var left = (end - Date.now()) / 1000;
    if (left > 0) {
      box.classList.remove("rest-done");
      labelEl.textContent = "Rest";
      timeEl.textContent = fmt(left);
      document.title = fmt(left) + " rest · " + title;
      alerted = false;
    } else {
      box.classList.add("rest-done");
      labelEl.textContent = "Rest over:";
      timeEl.textContent = "time for your next set";
      document.title = "Next set! · " + title;
      if (!alerted && left > -5) {
        alerted = true;
        statusEl.textContent = "Rest over. Time for your next set.";
        beep();
        if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
      }
      if (left < -120) stop();  // tidy up after two minutes
    }
  }

  function start(duration) {
    if (!duration) return;
    save("session", KEY_END, String(Date.now() + duration * 1000));
    if (!ticker) ticker = setInterval(render, 250);
    render();
  }
  function stop() { drop("session", KEY_END); render(); }

  // Adding a set starts the timer (it keeps running across the reload that saves the set).
  document.querySelectorAll("form.add-set").forEach(function (form) {
    form.addEventListener("submit", function () { if (seconds > 0) save("session", KEY_END, String(Date.now() + seconds * 1000)); });
  });
  box.querySelectorAll("[data-rest]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var end = parseInt(load("session", KEY_END), 10);
      var base = isNaN(end) || end < Date.now() ? Date.now() : end;
      var next = base + parseInt(btn.dataset.rest, 10) * 1000;
      if (next <= Date.now()) { stop(); return; }
      save("session", KEY_END, String(next)); render();
    });
  });
  document.getElementById("rest-skip").addEventListener("click", stop);
  var startBtn = document.getElementById("rest-start");
  if (startBtn) startBtn.addEventListener("click", function () { start(seconds || 90); });

  if (load("session", KEY_END)) { ticker = setInterval(render, 250); }
  render();
})();
