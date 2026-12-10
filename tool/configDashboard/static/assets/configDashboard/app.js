// Shared by every page: theme toggle, API calls and toast messages.

var THEME_KEY = "hbbtv-theme";

function isLightTheme() {
  return document.body.classList.contains("white-content");
}

function updateThemeToggle() {
  var label = document.querySelector("#theme-toggle .theme-label");
  if (label) label.textContent = isLightTheme() ? "Dark mode" : "Light mode";
}

document.getElementById("theme-toggle").addEventListener("click", function () {
  var light = !isLightTheme();
  document.body.classList.toggle("white-content", light);
  localStorage.setItem(THEME_KEY, light ? "light" : "dark");
  updateThemeToggle();
  document.dispatchEvent(new CustomEvent("themechange"));
});
updateThemeToggle();

function csrfToken() {
  var input = document.querySelector("input[name=csrfmiddlewaretoken]");
  return input ? input.value : "";
}

// POST JSON to the dashboard API; resolves with the JSON reply, rejects with an error message.
function postJson(url, body) {
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
    body: JSON.stringify(body),
  }).then(function (response) {
    return response.json().catch(function () { return {}; }).then(function (data) {
      if (!response.ok) throw new Error(data.error || "Could not save (" + response.status + ")");
      return data;
    });
  }, function () {
    throw new Error("Dashboard server not reachable");
  });
}

// Short message in the bottom-right corner. kind: "success" | "warning" | "error".
function showToast(message, kind) {
  var toast = document.createElement("div");
  toast.className = "app-toast app-toast-" + (kind || "success");
  toast.setAttribute("role", kind === "error" ? "alert" : "status");
  toast.textContent = message;
  document.getElementById("toast-area").appendChild(toast);
  setTimeout(function () { toast.classList.add("hide"); }, kind === "success" ? 2500 : 5000);
  setTimeout(function () { toast.remove(); }, kind === "success" ? 3000 : 5500);
}
