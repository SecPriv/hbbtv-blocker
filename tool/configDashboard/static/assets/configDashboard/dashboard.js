// Dashboard page: channel modes, HTTP setting, secure defaults, blocked-requests chart.

function readJson(id) {
  return JSON.parse(document.getElementById(id).textContent);
}

var channelNames = readJson("channel-names");
var blockedRequests = readJson("blocked-requests");

// ---------------------------------------------------------------- settings

function renderStatus(status) {
  var modes = Object.values(status.modes);
  document.getElementById("stat-protected").textContent = modes.filter(function (m) { return m !== "allow"; }).length;
  var http = document.getElementById("stat-http");
  http.textContent = status.http_blocked ? "Blocked" : "Allowed";
  http.className = "stat-value " + (status.http_blocked ? "text-ok" : "text-warn");
  document.getElementById("secure-badge").hidden = !status.secure_defaults;
  document.getElementById("secure-button").hidden = status.secure_defaults;

  Object.keys(status.modes).forEach(function (channel) {
    document.getElementById("mode-" + channel + "-" + status.modes[channel]).checked = true;
  });
  document.getElementById(status.http_blocked ? "http-block" : "http-allow").checked = true;
}

var currentStatus = readJson("initial-status");

function save(body, successMessage, kind) {
  return postJson("/api/settings", body).then(function (status) {
    currentStatus = status;
    renderStatus(status);
    showToast(successMessage, kind);
  }, function (error) {
    renderStatus(currentStatus); // put the switches back to what is actually saved
    showToast(error.message, "error");
  });
}

document.querySelectorAll(".channel-mode").forEach(function (input) {
  input.addEventListener("change", function () {
    var name = channelNames[input.dataset.channel];
    var blockAll = input.value === "block";
    save({ channel: input.dataset.channel, mode: input.value },
      blockAll ? name + ": all traffic blocked. Its HbbTV app will stop working."
               : name + " set to " + input.dataset.label,
      blockAll ? "warning" : "success");
  });
});

document.querySelectorAll(".http-mode").forEach(function (input) {
  input.addEventListener("change", function () {
    var block = input.value === "block";
    save({ http: input.value },
      block ? "Unencrypted HTTP blocked. Some apps may not load." : "Unencrypted HTTP allowed",
      block ? "warning" : "success");
  });
});

document.getElementById("secure-button").addEventListener("click", function () {
  save({ secure_defaults: true }, "Secure defaults applied: all channels set to No tracking, HTTP blocked");
});

renderStatus(currentStatus);

// ---------------------------------------------------------------- chart

var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
var PINK = "#e14eca";

function sum(values) {
  return values.reduce(function (a, b) { return a + b; }, 0);
}

function chartSeries(channel) {
  if (channel) return blockedRequests[channel];
  return MONTHS.map(function (_, i) {
    return sum(Object.values(blockedRequests).map(function (counts) { return counts[i] || 0; }));
  });
}

document.getElementById("stat-blocked").textContent =
  sum(chartSeries("")).toLocaleString();

var canvas = document.getElementById("blocked-chart");
var ctx = canvas.getContext("2d");
var fill = ctx.createLinearGradient(0, 230, 0, 50);
fill.addColorStop(1, "rgba(225,78,202,0.25)");
fill.addColorStop(0, "rgba(225,78,202,0)");

function gridColor() {
  return isLightTheme() ? "rgba(0,0,0,0.06)" : "rgba(255,255,255,0.06)";
}

var chart = new Chart(ctx, {
  type: "line",
  data: {
    labels: MONTHS,
    datasets: [{
      label: "Blocked requests",
      data: chartSeries(""),
      fill: true,
      backgroundColor: fill,
      borderColor: PINK,
      borderWidth: 2,
      pointBackgroundColor: PINK,
      pointRadius: 4,
      pointHoverRadius: 6,
      lineTension: 0.3,
    }],
  },
  options: {
    maintainAspectRatio: false,
    legend: { display: false },
    tooltips: {
      backgroundColor: "#f5f5f5", titleFontColor: "#333", bodyFontColor: "#666",
      xPadding: 12, yPadding: 8, mode: "index", intersect: false, displayColors: false,
    },
    scales: {
      yAxes: [{
        gridLines: { drawBorder: false, color: gridColor(), zeroLineColor: gridColor() },
        ticks: { beginAtZero: true, precision: 0, padding: 12, fontColor: "#9e9e9e" },
      }],
      xAxes: [{
        gridLines: { display: false, drawBorder: false },
        ticks: { padding: 12, fontColor: "#9e9e9e" },
      }],
    },
  },
});

document.getElementById("chart-channel").addEventListener("change", function (event) {
  chart.data.datasets[0].data = chartSeries(event.target.value);
  chart.update();
});

document.addEventListener("themechange", function () {
  var axis = chart.options.scales.yAxes[0].gridLines;
  axis.color = axis.zeroLineColor = gridColor();
  chart.update();
});
