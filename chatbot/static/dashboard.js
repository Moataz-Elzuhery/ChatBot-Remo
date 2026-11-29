// dashboard.js - اللي بيتحرك في صفحة الداشبورد
// فيه حاجتين: رسم الأعمدة، والبحث في الجدول


// 1) رسم أعمدة آخر 14 يوم
// البيانات جاية من البايثون جوه data-daily-counts في الـ HTML
function drawChart() {
  var chartBox = document.getElementById("chart");
  if (!chartBox) return;

  var days = JSON.parse(chartBox.dataset.dailyCounts);

  // أكبر عدد أسئلة في يوم، علشان نحسب ارتفاع كل عمود بالنسبة له
  // (بنبدأ من 1 علشان مانقسمش على صفر لو كل الأيام صفر)
  var biggestCount = 1;
  days.forEach(function (day) {
    if (day.count > biggestCount) biggestCount = day.count;
  });

  days.forEach(function (day) {
    var column = document.createElement("div");
    column.className = "chart-day" + (day.is_today ? " is-today" : "");

    var countText = document.createElement("span");   // الرقم فوق العمود
    countText.className = "chart-count";
    countText.textContent = day.count > 0 ? day.count : "";

    var bar = document.createElement("div");          // العمود نفسه
    bar.className = "chart-bar";
    bar.style.height = (day.count / biggestCount) * 100 + "%";

    var dateText = document.createElement("span");    // التاريخ تحت العمود
    dateText.textContent = day.label;

    column.appendChild(countText);
    column.appendChild(bar);
    column.appendChild(dateText);
    chartBox.appendChild(column);
  });
}


// 2) البحث في جدول آخر الأسئلة
// بنخبي الصفوف اللي مش فيها الكلمة المكتوبة
function filterTable() {
  var searchBox = document.getElementById("search-box");
  if (!searchBox) return; // مفيش جدول يعني مفيش بحث

  var tableRows = document.querySelectorAll("#questions-table tbody tr");
  var noResultsMessage = document.getElementById("no-results-message");
  var searchWord = searchBox.value.trim().toLowerCase();
  var visibleCount = 0;

  tableRows.forEach(function (row) {
    var isMatch = row.textContent.toLowerCase().indexOf(searchWord) !== -1;
    row.hidden = !isMatch;
    if (isMatch) visibleCount++;
  });

  // لو مفيش ولا صف طابق، نظهر الرسالة
  noResultsMessage.hidden = visibleCount > 0;
}

function setupSearch() {
  var searchBox = document.getElementById("search-box");
  if (searchBox) searchBox.addEventListener("input", filterTable);
}


// 3) التحديث التلقائي
var REFRESH_SECONDS = 30;   // كل كام ثانية الصفحة تتحدث
var refreshTimer = null;

// بنجيب نسخة جديدة من الصفحة ونبدل بس اللي جوه live-content (من غير ما الصفحة تعمل reload)
async function refreshDashboard() {
  var statusText = document.getElementById("refresh-status");
  try {
    var response = await fetch(window.location.href, { credentials: "same-origin" });
    if (!response.ok) throw new Error("status " + response.status);

    var newPage = new DOMParser().parseFromString(await response.text(), "text/html");
    var newContent = newPage.getElementById("live-content");
    if (!newContent) throw new Error("الصفحة الجديدة ناقصة");

    // نحفظ اللي كان مكتوب في البحث علشان مايتمسحش
    var oldBox = document.getElementById("search-box");
    var oldSearch = oldBox ? oldBox.value : "";
    var hadFocus = oldBox && document.activeElement === oldBox;

    document.getElementById("live-content").innerHTML = newContent.innerHTML;
    drawChart();
    setupSearch();

    var newBox = document.getElementById("search-box");
    if (newBox && oldSearch) {
      newBox.value = oldSearch;
      filterTable();
      if (hadFocus) newBox.focus();
    }
    statusText.textContent = "آخر تحديث: " + new Date().toLocaleTimeString("ar-EG");
  } catch (error) {
    statusText.textContent = "فشل التحديث، هنحاول تاني";
  }
}

// بيشغل أو يوقف التايمر حسب الـ checkbox
function scheduleRefresh() {
  clearInterval(refreshTimer);
  if (document.getElementById("auto-refresh").checked) {
    refreshTimer = setInterval(function () {
      if (!document.hidden) refreshDashboard(); // مانحدثش لو التاب مش قدامك
    }, REFRESH_SECONDS * 1000);
  }
}

function setupAutoRefresh() {
  document.getElementById("refresh-now").addEventListener("click", refreshDashboard);
  document.getElementById("auto-refresh").addEventListener("change", scheduleRefresh);
  scheduleRefresh();
}


drawChart();
setupSearch();
setupAutoRefresh();
