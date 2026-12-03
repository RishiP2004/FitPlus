// Goals form: show only the fields for the chosen goal type (PB-29).
(function () {
  var form = document.getElementById("goal-form");
  if (!form) return;
  function update() {
    var chosen = form.querySelector('input[name="goal_type"]:checked');
    form.querySelectorAll("[data-goal]").forEach(function (box) {
      box.hidden = !chosen || box.dataset.goal !== chosen.value;
    });
  }
  form.querySelectorAll('input[name="goal_type"]').forEach(function (r) { r.addEventListener("change", update); });
  update();
})();
