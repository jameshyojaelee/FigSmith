(function () {
  try {
    var saved = localStorage.getItem('figsmith:guide-theme');
    if (saved === 'dark' || saved === 'light') {
      document.documentElement.setAttribute('data-theme', saved);
    }
  } catch (_) {}
})();
