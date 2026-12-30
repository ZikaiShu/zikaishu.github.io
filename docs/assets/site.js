(() => {
  "use strict";
  const root = document.documentElement;
  const supported = ["en", "zh", "ja"];
  const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const write = (key, value) => { try { localStorage.setItem(key, value); } catch { /* Storage can be disabled. */ } };
  const savedTheme = read("homepage-theme");
  if (savedTheme === "light" || savedTheme === "dark") root.dataset.theme = savedTheme;

  const firstLanguage = () => {
    const preference = read("homepage-language");
    if (supported.includes(preference)) return preference;
    for (const candidate of navigator.languages || [navigator.language]) {
      const primary = (candidate || "").toLowerCase().split("-")[0];
      if (supported.includes(primary)) return primary;
    }
    return "en";
  };
  const legacySections = {
    about: "about/", "about-section": "about/", education: "about/#education",
    teaching: "about/#teaching", research: "research/", publications: "publications/",
    journal: "publications/#journal", conference: "publications/#conference",
    accepted: "publications/#accepted", patents: "publications/#patent",
    patent: "publications/#patent", "academic-profiles": "contact/#academic-profiles",
    contact: "contact/", cv: "about/#cv", awards: "about/#awards"
  };
  const hash = location.hash.slice(1);
  // Legacy section links retain their language and now open the matching real page.
  const atHome = /^\/(?:en\/|zh\/|ja\/)?(?:index\.html)?$/.test(location.pathname);
  const onRootAlias = root.hasAttribute("data-root-alias");
  if (atHome) {
    const language = onRootAlias ? firstLanguage() : root.dataset.locale;
    const workAnchor = (root.dataset.publicationAnchors || "").split(" ").includes(hash) && hash;
    const route = legacySections[hash] || (workAnchor ? "publications/#" + hash : "");
    if (route || onRootAlias) {
      const target = "/" + language + "/" + (route || "") + (!route ? location.hash : "");
      location.replace(target);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-language]").forEach(anchor => {
      anchor.addEventListener("click", () => write("homepage-language", anchor.dataset.language));
    });
    const selector = document.querySelector("#theme");
    if (selector) {
      selector.value = savedTheme === "light" || savedTheme === "dark" ? savedTheme : "system";
      selector.addEventListener("change", () => {
        if (selector.value === "system") delete root.dataset.theme;
        else root.dataset.theme = selector.value;
        write("homepage-theme", selector.value);
      });
    }
  });
})();
