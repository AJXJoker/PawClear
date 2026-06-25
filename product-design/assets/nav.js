// 高亮当前页面侧边栏链接
document.addEventListener('DOMContentLoaded', function () {
  var path = window.location.pathname.split('/').pop() || 'index.html';
  document.querySelectorAll('.sidebar nav a').forEach(function (a) {
    if (a.getAttribute('href') === path || a.getAttribute('href').endsWith(path)) {
      a.classList.add('active');
    }
  });
});
