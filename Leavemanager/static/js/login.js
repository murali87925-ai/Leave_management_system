// Login page helpers: show/hide password and a live countdown while login is blocked.
(function () {
  var pw = document.getElementById('password');
  var toggle = document.getElementById('togglePw');
  if (pw && toggle) {
    toggle.addEventListener('click', function () {
      var show = pw.type === 'password';
      pw.type = show ? 'text' : 'password';
      toggle.textContent = show ? 'Hide' : 'Show';
    });
  }

  var timer = document.getElementById('lockTimer');
  if (timer) {
    var left = parseInt(timer.dataset.seconds, 10);
    function tick() {
      var m = Math.floor(left / 60), s = left % 60;
      timer.textContent = m + ':' + (s < 10 ? '0' : '') + s;
      if (left <= 0) { window.location.href = window.location.pathname; return; }  // unblocked: reload
      left -= 1;
      setTimeout(tick, 1000);
    }
    tick();
  }
})();
