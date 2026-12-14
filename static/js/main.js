// 全局前端增强：自动消失提示、表单基础校验、图片预览
document.addEventListener('DOMContentLoaded', function () {
  // flash 提示 5 秒后自动淡出
  document.querySelectorAll('.flash').forEach(function (el) {
    setTimeout(function () {
      el.style.transition = 'opacity .5s';
      el.style.opacity = '0';
      setTimeout(function () { el.remove(); }, 500);
    }, 5000);
  });

  // 发布页图片本地预览
  var imgInput = document.querySelector('input[type=file][name=image]');
  if (imgInput) {
    imgInput.addEventListener('change', function () {
      var file = imgInput.files[0];
      if (!file) return;
      if (file.size > 8 * 1024 * 1024) {
        alert('图片不能超过 8MB');
        imgInput.value = '';
        return;
      }
    });
  }

  // 所有带 required 的表单提交前做一次轻校验（浏览器原生已处理，这里补充金额）
  document.querySelectorAll('form').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      var price = form.querySelector('input[name=price]');
      if (price && price.value !== '' && parseFloat(price.value) < 0) {
        e.preventDefault();
        alert('价格不能为负数');
      }
    });
  });
});
