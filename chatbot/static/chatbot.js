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
    '  <div class="rb-head"><span>ريمو — مساعد ريماس لاند</span>' +
    '  <button id="rb-close" aria-label="اقفل">×</button></div>' +
    '  <div id="rb-messages"></div>' +
    '  <form class="rb-form" id="rb-form" autocomplete="off">' +
    '    <input id="rb-input" type="text" placeholder="اكتب سؤالك هنا..." maxlength="500">' +
    '    <button type="button" id="rb-mic" aria-label="تسجيل رسالة صوتية" title="سجل رسالة صوتية">🎤</button>' +
    '    <button type="submit" id="rb-send" aria-label="ارسال">➤</button>' +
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
  var micBtn = document.getElementById("rb-mic");
  var sendBtn = document.getElementById("rb-send");
  var greeted = false;
  var recorder = null;
  var audioChunks = [];
  var mediaStream = null;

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

  function removeQuickReplies() {
    var old = messages.querySelector(".rb-quick");
    if (old) old.remove();
  }

  function showQuickReplies() {
    removeQuickReplies();
    var items = [
      { label: "أحدث العروض", query: "إيه أحدث العروض عندكم؟" },
      { label: "المنتجات والأسعار", query: "عندكم منتجات إيه؟" },
      { label: "إزاي أطلب؟", query: "إزاي أطلب أوردر؟" },
      { label: "الفروع والتواصل", query: "فين فروعكم وإزاي أتواصل معاكم؟" },
    ];
    var wrap = document.createElement("div");
    wrap.className = "rb-quick";
    items.forEach(function (item) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = item.label;
      btn.addEventListener("click", function () { sendText(item.query); });
      wrap.appendChild(btn);
    });
    messages.appendChild(wrap);
    messages.scrollTop = messages.scrollHeight;
  }

  function sendText(text) {
    removeQuickReplies();
    addMessage(text, "user");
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
        micBtn.disabled = false;
        input.focus();
      });
  }

  function toggle() {
    box.classList.toggle("open");
    if (box.classList.contains("open")) {
      if (!greeted) {
        addMessage(
          "أهلاً بحضرتك في ريماس لاند! أنا ريمو، مساعدك الشخصي هنا ❤️\nيسعدني أساعد حضرتك في أسعار المنتجات، أحدث العروض، أو خطوات الطلب في ثواني. تحب نبدأ بإيه يا فندم؟",
          "bot"
        );
        showQuickReplies();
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
    input.value = "";
    sendText(text);
  });

  function sendAudioBlob(blob, mime) {
    removeQuickReplies();
    var userBubble = addMessage("🎤 رسالة صوتية...", "user");
    sendBtn.disabled = true;
    micBtn.disabled = true;
    var typing = addMessage("...", "bot");
    typing.classList.add("rb-typing");

    var ext = mime.indexOf("ogg") !== -1 ? "ogg" : "webm";
    var fd = new FormData();
    fd.append("audio", blob, "voice." + ext);
    fd.append("user_id", visitorId());
    fd.append("channel", "web");

    fetch(API_URL, { method: "POST", body: fd })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        typing.remove();
        if (data.transcript) {
          userBubble.textContent = "🎤 " + data.transcript;
        }
        addMessage(data.reply, "bot", data.message_id);
      })
      .catch(function () {
        typing.remove();
        addMessage("حصلت مشكلة في إرسال الرسالة الصوتية، جرب تاني بعد شوية.", "bot");
      })
      .finally(function () {
        sendBtn.disabled = false;
        micBtn.disabled = false;
        input.focus();
      });
  }

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
    micBtn.style.display = "none";
  } else {
    micBtn.addEventListener("click", function () {
      if (recorder && recorder.state === "recording") {
        recorder.stop();
        return;
      }
      navigator.mediaDevices.getUserMedia({ audio: true })
        .then(function (stream) {
          mediaStream = stream;
          audioChunks = [];
          var opts = {};
          if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported("audio/webm")) {
            opts.mimeType = "audio/webm";
          } else if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported("audio/ogg")) {
            opts.mimeType = "audio/ogg";
          }
          recorder = new MediaRecorder(stream, opts);
          recorder.ondataavailable = function (ev) {
            if (ev.data && ev.data.size > 0) audioChunks.push(ev.data);
          };
          recorder.onstop = function () {
            micBtn.classList.remove("recording");
            micBtn.textContent = "🎤";
            input.disabled = false;
            input.placeholder = "اكتب سؤالك هنا...";
            if (mediaStream) {
              mediaStream.getTracks().forEach(function (t) { t.stop(); });
              mediaStream = null;
            }
            var mime = recorder.mimeType || "audio/webm";
            var blob = new Blob(audioChunks, { type: mime });
            if (blob.size > 0) sendAudioBlob(blob, mime);
          };
          recorder.start();
          removeQuickReplies();
          micBtn.classList.add("recording");
          micBtn.textContent = "⏹";
          input.disabled = true;
          input.placeholder = "جاري التسجيل... اضغط ⏹ للإرسال";
        })
        .catch(function () {
          addMessage("من فضلك اسمح للمتصفح باستخدام الميكروفون أو اكتب سؤالك هنا.", "bot");
        });
    });
  }
})();
