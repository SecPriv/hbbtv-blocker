// Blocklist page: add and remove custom blocked domains.

var list = document.getElementById("domain-list");
var input = document.getElementById("domain-input");
var errorText = document.getElementById("domain-error");

function renderDomains(domains) {
  list.innerHTML = "";
  domains.forEach(function (domain) {
    var item = document.createElement("li");
    var name = document.createElement("span");
    name.textContent = domain;
    var button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-link btn-icon remove-domain";
    button.dataset.domain = domain;
    button.title = "Unblock " + domain;
    button.setAttribute("aria-label", button.title);
    button.innerHTML = '<i class="tim-icons icon-trash-simple"></i>';
    item.append(name, button);
    list.appendChild(item);
  });
  document.getElementById("domain-empty").hidden = domains.length > 0;
}

document.getElementById("add-domain").addEventListener("submit", function (event) {
  event.preventDefault();
  errorText.textContent = "";
  postJson("/api/blocklist", { add: input.value }).then(function (data) {
    renderDomains(data.domains);
    showToast(data.domains[data.domains.length - 1] + " blocked");
    input.value = "";
  }, function (error) {
    errorText.textContent = error.message;
  });
  input.focus();
});

list.addEventListener("click", function (event) {
  var button = event.target.closest(".remove-domain");
  if (!button) return;
  var domain = button.dataset.domain;
  postJson("/api/blocklist", { remove: domain }).then(function (data) {
    renderDomains(data.domains);
    showToast(domain + " unblocked");
  }, function (error) {
    showToast(error.message, "error");
  });
});
