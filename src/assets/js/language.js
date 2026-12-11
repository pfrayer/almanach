// Recipes are in French, cheatsheets in English (see
// overrides/partials/language.html). A full page load gets the right
// <html lang> and labels, but instant navigation only swaps the content:
// sync the document language and the header search button from the marker
// that overrides/main.html puts in it. (The search dialog itself is
// English-only in Zensical for now.)

const SEARCH_LABEL = { fr: "Recherche", en: "Search" };

document$.subscribe(() => {
  const marker = document.querySelector("[data-page-lang]");
  if (!marker) return;
  const lang = marker.dataset.pageLang;
  document.documentElement.lang = lang;
  const search = document.querySelector(".md-search__button");
  if (search && SEARCH_LABEL[lang]) {
    search.textContent = SEARCH_LABEL[lang];
    search.closest(".md-search")?.setAttribute("aria-label", SEARCH_LABEL[lang]);
  }
});

// The 404 page's search button opens the header search.
document.addEventListener("click", (event) => {
  if (!event.target.closest(".not-found__search")) return;
  document.querySelector(".md-search__button")?.click();
});
