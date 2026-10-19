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

  // Early-access form: focus the first problem, and stop double submits.
  const form = document.querySelector("[data-lead-form]");
  if (form) {
    form.querySelector('[aria-invalid="true"]')?.focus();
    // Once someone edits a flagged field, stop showing its old error.
    form.addEventListener("input", (e) => {
      const field = e.target;
      if (field.getAttribute("aria-invalid") !== "true") return;
      field.removeAttribute("aria-invalid");
      document.getElementById(`${field.id}-error`)?.remove();
      field.removeAttribute("aria-describedby");
    });
    form.addEventListener("submit", () => {
      const button = form.querySelector("[data-submit]");
      button.setAttribute("aria-busy", "true");
      // Disable after the browser has captured the form data.
      setTimeout(() => { button.disabled = true; }, 0);
    });
  }
})();
