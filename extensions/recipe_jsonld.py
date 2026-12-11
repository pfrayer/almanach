"""schema.org `Recipe` data (JSON-LD) for the recipe pages.

Read from the rendered HTML of a page in the AGENTS.md recipe format, before
extensions/recipes.py rewrites it: for each "Ingrédients" heading, a recipe
named after the heading above it: the page `# Title`, or the `## Recipe` of a
page holding several (`Title : recipe` when the page title does not already
name it, e.g. `Flan pâtissier : version simple`), with

- `recipeYield` from the `Pour …` sentence of the servings/times line;
- `prepTime` / `cookTime` / `totalTime` from `Préparation : …`, `Cuisson : …`
  and `Préparation et cuisson : …` (first duration, the lower bound of a
  range); other labels (Repos, Levée…) have no schema.org field;
- `recipeIngredient` from the ingredients table, group rows left out;
- `recipeInstructions` from the numbered steps, the bold title as step name.

Anything missing is left out rather than guessed. Google shows a recipe as a
rich result only with an `image`, which the recipes do not have yet.
"""

import json
import re
from html.parser import HTMLParser

SENTENCE = re.compile(r"\.\s+")
LABELLED = re.compile(r"^([^:]{1,40}?) : (.+)$", re.DOTALL)
# "1 h 30", "12 à 15 min", "3 h": the first duration in a value.
DURATION = re.compile(r"(\d+)(?:\s*à\s*\d+)?\s*(h|min)\b(?:\s*(\d+)\b)?")
TIMES = {
    "Préparation": "prepTime",
    "Cuisson": "cookTime",
    "Préparation et cuisson": "totalTime",
}


class _Blocks(HTMLParser):
    """Flatten a page into headings, paragraphs, table rows and steps."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self._tag = None  # block being read: "h1".."h3", "p", "td"/"th", "li"
        self._text = []
        self._strong = None  # first bold text of the current step
        self._in_strong = False
        self._row = None
        self._ol = 0
        self._li = 0
        self._skip = 0  # inside <script> or <style>

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in ("h1", "h2", "h3", "p") and self._li == 0 and self._tag is None:
            self._tag, self._text = tag, []
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._tag, self._text = tag, []
        elif tag == "ol":
            self._ol += 1
        elif tag == "li" and self._ol:
            self._li += 1
            if self._ol == 1 and self._li == 1:
                self._tag, self._text, self._strong = "li", [], None
        elif tag == "strong" and self._tag == "li" and self._strong is None:
            self._in_strong, self._strong = True, ""

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip -= 1
        elif tag == self._tag and tag in ("h1", "h2", "h3", "p"):
            self.blocks.append((tag, self._flush()))
        elif tag in ("td", "th") and self._tag == tag:
            self._row.append(self._flush())
        elif tag == "tr" and self._row is not None:
            self.blocks.append(("row", self._row))
            self._row = None
        elif tag == "strong":
            self._in_strong = False
        elif tag == "li" and self._li:
            if self._ol == 1 and self._li == 1 and self._tag == "li":
                self.blocks.append(("step", self._flush(), (self._strong or "").strip()))
            self._li -= 1
        elif tag == "ol" and self._ol:
            self._ol -= 1

    def handle_data(self, data):
        if self._skip or self._tag is None:
            return
        self._text.append(data)
        if self._in_strong:
            self._strong += data

    def _flush(self):
        self._tag = None
        return " ".join("".join(self._text).split())


def _duration(value):
    match = DURATION.search(value)
    if not match:
        return None
    number, unit, minutes = match.groups()
    if unit == "min":
        return f"PT{number}M"
    return f"PT{number}H{minutes}M" if minutes else f"PT{number}H"


def _facts(text, recipe):
    for sentence in SENTENCE.split(text.strip().rstrip(".")):
        sentence = sentence.strip()
        if sentence.startswith("Pour "):
            recipe["recipeYield"] = sentence[len("Pour "):]
            continue
        match = LABELLED.match(sentence)
        if match and match.group(1) in TIMES:
            duration = _duration(match.group(2))
            if duration:
                recipe[TIMES[match.group(1)]] = duration


def _lower_first(text):
    # "Œufs" -> "œufs", "À température" -> "à température", but "AOP" stays
    return text if text[1:2].isupper() else text[:1].lower() + text[1:]


def _name(headings, depth):
    name = headings.get(depth - 1, "")
    title = headings.get(1, "")
    if depth > 2 and title and name.lower() not in title.lower():
        return f"{title} : {_lower_first(name)}"
    return name


def _ingredient(cells):
    name, qty, note = (cells + ["", "", ""])[:3]
    if qty[:1].isdigit() or qty[:1] in "½¼¾":
        text = f"{qty} {_lower_first(name)}"
    elif qty:
        text = f"{name}, {_lower_first(qty)}"
    else:
        text = name
    return f"{text} ({_lower_first(note)})" if note else text


def recipes(html, description=None):
    """The schema.org Recipe objects of a rendered page, possibly none."""
    parser = _Blocks()
    parser.feed(html)
    found, recipe, section, level = [], None, None, 0
    headings = {}  # last heading text per level
    previous = None
    for block in parser.blocks:
        kind = block[0]
        if kind in ("h1", "h2", "h3"):
            depth, text = int(kind[1]), block[1]
            if text == "Ingrédients" and depth > 1:
                recipe = {
                    "@context": "https://schema.org",
                    "@type": "Recipe",
                    "name": _name(headings, depth),
                    "inLanguage": "fr",
                }
                if description:
                    recipe["description"] = description
                if previous and previous[0] == "p":
                    _facts(previous[1], recipe)
                recipe["recipeIngredient"] = []
                recipe["recipeInstructions"] = []
                found.append(recipe)
                section, level = "ingredients", depth
            elif text == "Étapes" and recipe is not None and depth == level:
                section = "steps"
            else:
                headings[depth] = text
                if recipe is not None and depth <= level:
                    recipe, section = None, None
        elif kind == "row" and section == "ingredients":
            cells = block[1]
            is_header = cells[:1] == ["Ingrédient"]
            is_group = len(cells) > 1 and not any(cells[1:])
            if cells and not is_header and not is_group:
                recipe["recipeIngredient"].append(_ingredient(cells))
        elif kind == "step" and section == "steps":
            step = {"@type": "HowToStep", "text": block[1]}
            if block[2]:
                step["name"] = block[2].rstrip(" :")
            recipe["recipeInstructions"].append(step)
        previous = block
    return [r for r in found if r["name"] and r["recipeIngredient"]]


def script(recipe):
    # a "</" inside the JSON would close the script element
    data = json.dumps(recipe, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{data}</script>'
