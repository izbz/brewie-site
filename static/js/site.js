// Small progressive enhancements. The site works without this file.
(() => {
  const header = document.querySelector("[data-header]");
  const toggle = document.querySelector("[data-nav-toggle]");
  const nav = document.getElementById("site-nav");

  // Hairline under the header once the page scrolls.
  const onScroll = () => header?.toggleAttribute("data-scrolled", window.scrollY > 8);
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  // Mobile menu.
  const setOpen = (open) => {
    toggle.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("is-open", open);
  };
  toggle?.addEventListener("click", () => setOpen(toggle.getAttribute("aria-expanded") !== "true"));
  nav?.addEventListener("click", (e) => { if (e.target.closest("a")) setOpen(false); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && toggle?.getAttribute("aria-expanded") === "true") {
      setOpen(false);
      toggle.focus();
    }
  });

  const NAME_KEY = "brewie-lead-name";

  // Early-access form: focus the first problem, and stop double submits.
  const form = document.querySelector("[data-lead-form]");
  if (form) {
    form.querySelector('[aria-invalid="true"]')?.focus();
    // Once someone edits a flagged field, stop showing its old error.
    form.addEventListener("input", (e) => clearError(e.target));

    if (form.hasAttribute("data-endpoint")) {
      setUpStaticForm(form);
    } else {
      form.addEventListener("submit", () => {
        const button = form.querySelector("[data-submit]");
        button.setAttribute("aria-busy", "true");
        // Disable after the browser has captured the form data.
        setTimeout(() => { button.disabled = true; }, 0);
      });
    }
  }

  // Static thanks page: the server can't know the name, so the form left it here.
  const nameSlot = document.querySelector("[data-first-name]");
  if (nameSlot && document.body.hasAttribute("data-static")) {
    try {
      const name = sessionStorage.getItem(NAME_KEY);
      if (name) nameSlot.textContent = `, ${name}`;
      sessionStorage.removeItem(NAME_KEY);
    } catch { /* storage blocked: thank them without the name */ }
  }

  function clearError(field) {
    if (field.getAttribute("aria-invalid") !== "true") return;
    field.removeAttribute("aria-invalid");
    field.removeAttribute("aria-describedby");
    document.getElementById(`${field.id}-error`)?.remove();
  }

  // The GitHub Pages build has no server. Check the form here, then post it to the
  // form service, or hand it to the visitor's email app when no service is set up.
  function setUpStaticForm(form) {
    const messages = JSON.parse(form.dataset.errors);
    const endpoint = form.dataset.endpoint;
    const alertBox = document.querySelector("[data-form-alert]");
    const alertText = alertBox.querySelector("[data-form-alert-text]");
    const button = form.querySelector("[data-submit]");
    const errorIcon = form.querySelector("template[data-error-icon]").innerHTML;
    const field = (name) => form.elements.namedItem(name);
    const value = (name) => field(name).value.trim();

    form.noValidate = true;

    // Which button brought them here (the Flask version reads this on the server).
    const from = new URLSearchParams(location.search).get("from");
    if (from) field("source").value = from.toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 40);

    const showAlert = (text, info = false) => {
      alertText.textContent = text;
      alertBox.classList.toggle("is-info", info);
      alertBox.hidden = false;
    };

    const flag = (input, message) => {
      const error = document.createElement("p");
      error.className = "field-error";
      error.id = `${input.id}-error`;
      error.innerHTML = errorIcon;
      error.append(` ${message}`);
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", error.id);
      input.after(error);
    };

    const validate = () => {
      const errors = {};
      if (!value("name")) errors.name = messages.name;
      if (!value("email")) errors.email = messages.email_missing;
      else if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value("email"))) errors.email = messages.email_invalid;
      if (!value("brewery")) errors.brewery = messages.brewery;
      return errors;
    };

    const selectedLabel = (name) => (value(name) ? field(name).selectedOptions[0].textContent : "");

    const mailtoLink = (data) => {
      const lines = [
        ["Name", value("name")],
        ["Email", value("email")],
        ["Brewery", value("brewery")],
        ["Role", selectedLabel("role")],
        ["Fermenters", selectedLabel("fermenters")],
        ["Packaging", data.getAll("packaging").join(", ")],
        ["Uses today", selectedLabel("current_tool")],
      ].filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`);
      const note = value("message");
      const body = lines.join("\n") + (note ? `\n\n${note}` : "");
      const subject = `Early access: ${value("brewery")}`;
      return `mailto:${form.dataset.contact}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    };

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (button.disabled) return;
      form.querySelectorAll('[aria-invalid="true"]').forEach(clearError);
      alertBox.hidden = true;

      const errors = validate();
      const invalid = Object.keys(errors);
      if (invalid.length) {
        invalid.forEach((name) => flag(field(name), errors[name]));
        showAlert(`Please check the ${invalid.length === 1 ? "field" : "fields"} marked below.`);
        field(invalid[0]).focus();
        return;
      }

      const data = new FormData(form);
      try { sessionStorage.setItem(NAME_KEY, value("name").split(/\s+/)[0]); } catch { /* optional */ }

      // Bots fill in the hidden field; send them to the thanks page without sending anything.
      if (form.querySelector(".hp input").value) {
        location.href = form.dataset.thanksUrl;
        return;
      }

      if (!endpoint) {
        location.href = mailtoLink(data);
        showAlert("Your email app should open with your details filled in. Send the email and we'll be in touch.", true);
        return;
      }

      data.set("packaging", data.getAll("packaging").join(", "));
      data.set("_subject", `Brewie early access: ${value("brewery")}`);
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      try {
        const response = await fetch(endpoint, { method: "POST", body: data, headers: { Accept: "application/json" } });
        if (!response.ok) throw new Error(`Form service answered ${response.status}`);
        location.href = form.dataset.thanksUrl;
      } catch (err) {
        console.error(err);
        button.disabled = false;
        button.removeAttribute("aria-busy");
        showAlert(`We couldn't send that just now. Please try again, or email ${form.dataset.contact}.`);
        alertBox.scrollIntoView({ block: "center" });
      }
    });
  }
})();
