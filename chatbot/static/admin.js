// admin.js - بيطلب تأكيد قبل أي زرار فيه data-confirm (زي "مسح")
document.addEventListener("click", function (event) {
  var button = event.target.closest("[data-confirm]");
  if (button && !confirm(button.dataset.confirm)) {
    event.preventDefault();
  }
});
