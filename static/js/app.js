// Shows a spinner and prevents double submission while the analysis pipeline runs.
document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("form[data-loading]").forEach(function (form) {
        form.addEventListener("submit", function () {
            var btn = form.querySelector("button[type=submit]");
            if (btn) {
                btn.disabled = true;
                btn.classList.add("loading");
                var label = btn.querySelector(".label");
                if (label) label.textContent = form.getAttribute("data-loading");
            }
        });
    });
});
