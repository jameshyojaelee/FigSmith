(function () {
  try {
    var saved = localStorage.getItem('figsmith:theme');
    if (saved === 'light' || saved === 'dark') {
      document.documentElement.dataset.theme = saved;
    }
  } catch (_) {}
})();
