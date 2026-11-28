// Shows a live count of working days (Sundays skipped) while the employee picks dates.
(function () {
  var from = document.getElementById('id_from_date');
  var to = document.getElementById('id_to_date');
  var out = document.getElementById('dayCount');
  var note = document.getElementById('summaryNote');
  var balance = parseInt(document.getElementById('summary').dataset.balance, 10);
  if (!from || !to) return;

  function countDays(a, b) {
    var n = 0;
    for (var d = new Date(a); d <= b; d.setDate(d.getDate() + 1)) {
      if (d.getDay() !== 0) n++;            // getDay(): Sunday = 0
    }
    return n;
  }

  function update() {
    if (!from.value || !to.value) { out.textContent = '0'; return; }
    var a = new Date(from.value + 'T00:00:00');
    var b = new Date(to.value + 'T00:00:00');
    if (b < a) { out.textContent = '0'; note.textContent = 'The to date must not be before the from date.'; return; }
    var days = countDays(a, b);
    out.textContent = days;
    note.textContent = days > balance
      ? 'This is more than your balance, so it cannot be approved.'
      : 'This will use ' + days + ' of your ' + balance + ' days.';
  }

  from.addEventListener('change', function () {
    if (from.value) to.min = from.value;     // to date cannot be before from date
    update();
  });
  to.addEventListener('change', update);
  update();
})();
