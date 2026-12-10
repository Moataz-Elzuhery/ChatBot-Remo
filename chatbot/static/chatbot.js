// ويدجت الشات - بيتحط في أي صفحة بسطر script واحد
(function () {
  var API_URL = "/chat";

  // معرف الزائر: بيتحفظ في التاب علشان البوت يفتكر المحادثة (بيتمسح لما التاب يتقفل)
  function visitorId() {
    try {
      var id = sessionStorage.getItem("rb_visitor");
      if (!id) {
        id = Math.random().toString(36).slice(2) + Date.now().toString(36);
        sessionStorage.setItem("rb_visitor", id);
      }
      return id;
    } catch (e) {
      return ""; // المتصفح مانع التخزين: البوت هيستخدم IP الزائر
    }
  }

  var html =
    '<button id="rb-launcher" aria-label="افتح الشات">💬</button>' +
    '<div id="rb-box" role="dialog" aria-label="شات ريماس لاند">' +
    '  <div class="rb-head"><span>اسأل ريماس لاند</span>' +
    '  <button id="rb-close" aria-label="اقفل">×</button></div>' +
    '  <div id="rb-messages"></div>' +
    '  <form class="rb-form" id="rb-form" autocomplete="off">' +
    '    <input id="rb-input" type="text" placeholder="اكتب سؤالك هنا..." maxlength="500">' +
    '    <button type="submit" aria-label="ارسال">➤</button>' +
    "  </form>" +
    "</div>";

  var wrap = document.createElement("div");
  wrap.innerHTML = html;
  document.body.appendChild(wrap);

  var launcher = document.getElementById("rb-launcher");
  var box = document.getElementById("rb-box");
  var messages = document.getElementById("rb-messages");
  var form = document.getElementById("rb-form");
  var input = document.getElementById("rb-input");
  var sendBtn = form.querySelector("button");
  var greeted = false;

  // نحول اللينكات لروابط قابلة للضغط (من غير innerHTML علشان الأمان)
  function fillText(el, text) {
    var parts = text.split(/(https?:\/\/\S+)/g);
    parts.forEach(function (part) {
      if (/^https?:\/\//.test(part)) {
        var a = document.createElement("a");
        a.href = part;
        a.target = "_blank";
        a.rel = "noopener";
        a.textContent = part;
        el.appendChild(a);
      } else {
        el.appendChild(document.createTextNode(part));
      }
    });
  }

  function sendFeedback(msgId, rating, bar, chosenBtn) {
    var btns = bar.querySelectorAll("button");
    btns.forEach(function (b) { b.disabled = true; });
    chosenBtn.classList.add("rb-picked");
    fetch("/chat/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message_id: msgId, rating: rating, user_id: visitorId(), channel: "web" }),
    }).catch(function () {});
  }

  function addMessage(text, who, msgId) {
    var div = document.createElement("div");
    div.className = "rb-msg " + (who === "user" ? "rb-user" : "rb-bot");
    fillText(div, text);
    if (who === "bot" && msgId) {
      var bar = document.createElement("div");
      bar.className = "rb-fb";
      var up = document.createElement("button");
      up.type = "button";
      up.textContent = "👍";
      up.setAttribute("aria-label", "رد مفيد");
      var down = document.createElement("button");
      down.type = "button";
      down.textContent = "👎";
      down.setAttribute("aria-label", "رد غير مفيد");
      up.addEventListener("click", function () { sendFeedback(msgId, 1, bar, up); });
      down.addEventListener("click", function () { sendFeedback(msgId, -1, bar, down); });
      bar.appendChild(up);
      bar.appendChild(down);
      div.appendChild(bar);
    }
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;
    return div;
  }

  function toggle() {
    box.classList.toggle("open");
    if (box.classList.contains("open")) {
      if (!greeted) {
        addMessage("أهلاً بيك 👋 اسألني عن ريماس لاند، الخدمات، أو إزاي تتواصل معانا.", "bot");
        greeted = true;
      }
      input.focus();
    }
  }

  launcher.addEventListener("click", toggle);
  document.getElementById("rb-close").addEventListener("click", toggle);

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text) return;

    addMessage(text, "user");
    input.value = "";
    sendBtn.disabled = true;

    var typing = addMessage("...", "bot");
    typing.classList.add("rb-typing");

    fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, user_id: visitorId(), channel: "web" }),
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        typing.remove();
        addMessage(data.reply, "bot", data.message_id);
      })
      .catch(function () {
        typing.remove();
        addMessage("حصلت مشكلة في الاتصال، جرب تاني بعد شوية.", "bot");
      })
      .finally(function () {
        sendBtn.disabled = false;
        input.focus();
      });
  });
})();
