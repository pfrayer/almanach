// Recipe pages: tap an ingredient row to tick it off (kept across reloads),
// copy the unticked ones as a plain-text shopping list, and keep the screen awake while the page is open.
// The markup (`table[data-ingredients]`, group rows) comes from
// hooks/recipes.py at build time.
// `document$` is Material's page-load observable: it also fires on instant
// navigation, where DOMContentLoaded does not.

let wakeLock = null;

async function keepAwake() {
  if (!("wakeLock" in navigator) || document.visibilityState !== "visible") return;
  try {
    wakeLock = await navigator.wakeLock.request("screen");
  } catch {
    // Refused (battery saver, unsupported context): not worth reporting.
  }
}

function releaseWakeLock() {
  if (wakeLock) {
    wakeLock.release();
    wakeLock = null;
  }
}

function isRecipePage() {
  // Recipes live under /docs/cook/, but not the index page itself.
  return /\/docs\/cook\/.+/.test(location.pathname);
}

// Ticked rows, per page, as "table:row" keys. Storage can be unavailable
// (private browsing, blocked site data): the checklist then just forgets.
function storageKey() {
  return `almanach:ingredients:${location.pathname}`;
}

function loadTicked() {
  try {
    return new Set(JSON.parse(localStorage.getItem(storageKey())) || []);
  } catch {
    return new Set();
  }
}

function saveTicked(ticked) {
  try {
    if (ticked.size) localStorage.setItem(storageKey(), JSON.stringify([...ticked]));
    else localStorage.removeItem(storageKey());
  } catch {
    // Not persisted; the page still works.
  }
}

// The recipe's name: the page title or, on a page with several ingredients
// tables, the closest heading of a higher level than "Ingrédients".
function recipeTitle(table) {
  const tables = document.querySelectorAll(".md-typeset table[data-ingredients]");
  const above = [...document.querySelectorAll(".md-typeset :is(h1, h2, h3)")].filter(
    (h) => h.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
  const section = above.at(-1);
  const heading =
    tables.length > 1 ? above.findLast((h) => h.tagName < section.tagName) : above[0];
  if (!heading) return "";
  const copy = heading.cloneNode(true);
  copy.querySelectorAll(".headerlink").forEach((link) => link.remove());
  return copy.textContent.trim();
}

// "- Beurre : 60 g - Ou margarine", leaving out empty cells.
function shoppingLine(row) {
  const [name, quantity, note] = [...row.cells].map((cell) => cell.textContent.trim());
  return `- ${name}${quantity ? ` : ${quantity}` : ""}${note ? ` - ${note}` : ""}`;
}

const COPY_ICONS = `
  <svg class="ingredients-bar__icon" viewBox="0 0 24 24" aria-hidden="true">
    <g class="ingredients-bar__clipboard">
      <rect x="5" y="4.5" width="14" height="16.5" rx="2.5"/>
      <path d="M9 4.5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 4.5V7H9zM9 12h6M9 16h4"/>
    </g>
    <path class="ingredients-bar__check" d="M5 12.5l4.5 4.5L19 7"/>
  </svg>`;

// The label stays in place (hidden) under the "Copié !" status, so the button
// keeps its width. Only the status is announced, not each count change.
function copyButton(table, remainingRows) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "ingredients-bar__copy";
  button.innerHTML = `${COPY_ICONS}
    <span class="ingredients-bar__text">
      <span class="ingredients-bar__label"></span>
      <span class="ingredients-bar__status" role="status"></span>
    </span>`;
  const status = button.querySelector(".ingredients-bar__status");
  let timer;
  const show = (state, text) => {
    button.dataset.state = state;
    status.textContent = text;
  };
  button.addEventListener("click", async () => {
    const lines = [recipeTitle(table), ...remainingRows().map(shoppingLine)];
    try {
      await navigator.clipboard.writeText(lines.filter(Boolean).join("\n"));
      show("copied", "Copié !");
    } catch {
      // Refused, or not served over HTTPS.
      show("failed", "Copie impossible");
    }
    clearTimeout(timer);
    timer = setTimeout(() => show("idle", ""), 2000);
  });
  return button;
}

function enableIngredientChecklist() {
  const ticked = loadTicked();
  const tables = document.querySelectorAll(".md-typeset table[data-ingredients]");

  tables.forEach((table, tableIndex) => {
    const rows = [...table.querySelectorAll("tbody tr:not(.ingredients__group)")];

    const bar = document.createElement("div");
    bar.className = "ingredients-bar";
    const hint = document.createElement("p");
    hint.className = "ingredients-bar__hint";
    hint.textContent = "Touchez un ingrédient pour le cocher.";
    const reset = document.createElement("button");
    reset.type = "button";
    reset.className = "ingredients-bar__reset";
    reset.textContent = "Tout décocher";
    const remainingRows = () =>
      rows.filter((row) => !row.classList.contains("ingredients__row--done"));
    const copy = copyButton(table, remainingRows);
    const copyLabel = copy.querySelector(".ingredients-bar__label");
    bar.append(hint, reset, copy);
    // Material wraps tables in .md-typeset__scrollwrap: put the bar above it.
    const wrapper = table.closest(".md-typeset__scrollwrap") || table;
    wrapper.before(bar);

    const untickers = [];
    const refresh = () => {
      const remaining = remainingRows().length;
      reset.hidden = remaining === rows.length;
      copy.disabled = remaining === 0;
      copyLabel.textContent = `Copier la liste (${remaining})`;
    };

    rows.forEach((row, rowIndex) => {
      const key = `${tableIndex}:${rowIndex}`;
      const set = (done) => {
        row.classList.toggle("ingredients__row--done", done);
        row.setAttribute("aria-checked", String(done));
        if (done) ticked.add(key);
        else ticked.delete(key);
      };
      row.tabIndex = 0;
      row.setAttribute("role", "checkbox");
      set(ticked.has(key));
      const toggle = () => {
        set(!row.classList.contains("ingredients__row--done"));
        saveTicked(ticked);
        refresh();
      };
      row.addEventListener("click", toggle);
      row.addEventListener("keydown", (event) => {
        if (event.key === " " || event.key === "Enter") {
          event.preventDefault();
          toggle();
        }
      });
      untickers.push(() => set(false));
    });

    reset.addEventListener("click", () => {
      untickers.forEach((untick) => untick());
      saveTicked(ticked);
      refresh();
    });
    refresh();
  });
}

document$.subscribe(() => {
  if (isRecipePage()) {
    enableIngredientChecklist();
    if (!wakeLock) keepAwake();
  } else {
    releaseWakeLock();
  }
});

// The browser drops the lock when the tab is hidden: take it back on return.
document.addEventListener("visibilitychange", () => {
  if (isRecipePage() && document.visibilityState === "visible") {
    wakeLock = null;
    keepAwake();
  }
});
