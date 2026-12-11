"""Markdown extension: mark up recipe pages.

Recipes follow the format in AGENTS.md. This extension turns that convention
into markup the theme can style, so nothing depends on JavaScript or shifts on
load:

- the servings/times paragraph right before "Ingrédients" becomes a list of
  facts ("Pour 6 personnes", "Cuisson : 25 min à 180 °C"…);
- the ingredients table gets `data-ingredients` (an attribute, not a class:
  the theme only styles `table:not([class])`);
- group rows (`| **Pâte** | | |`) get the `ingredients__group` class.

It runs on every page (an extension does not know which page it renders), so
the patterns only match the recipe structure: a paragraph followed by an
"Ingrédients" heading, a table whose first header is "Ingrédient".

Loaded from the config as `extensions.recipes`: the build runs from the repo
root, which must be importable (`PYTHONPATH=.`).
"""

import re

from markdown import Extension
from markdown.postprocessors import Postprocessor

FACTS = re.compile(
    r"<p>((?:(?!</p>).)*)</p>(\s*<h[23] id=\"ingredients[^\"]*\")", re.DOTALL
)
TABLE = re.compile(r"<table>(\s*<thead>\s*<tr>\s*<th>Ingrédient</th>)")
GROUP_ROW = re.compile(
    r"<tr>(\s*<td><strong>[^<]*</strong></td>(?:\s*<td></td>)+\s*</tr>)"
)
# "Cuisson : 25 min à 180 °C" -> label "Cuisson", value "25 min à 180 °C".
LABELLED = re.compile(r"^([^:]{1,40}?) : (.+)$", re.DOTALL)


def _fact(sentence):
    match = LABELLED.match(sentence)
    if not match:
        return f"<li>{sentence}</li>"
    label, value = match.groups()
    return (
        f'<li><span class="recipe-facts__label">{label}</span> '
        f"{value}</li>"
    )


def _facts(match):
    text, heading = match.groups()
    # Sentences end with ". "; numbers use a decimal comma, so a period is
    # always a sentence boundary here.
    sentences = [s.strip() for s in re.split(r"\.\s+", text.strip().rstrip("."))]
    items = "".join(_fact(s) for s in sentences if s)
    return f'<ul class="recipe-facts">{items}</ul>{heading}'


class RecipePostprocessor(Postprocessor):
    def run(self, text):
        text = FACTS.sub(_facts, text)
        text = TABLE.sub(r"<table data-ingredients>\1", text)
        return GROUP_ROW.sub(r'<tr class="ingredients__group">\1', text)


class RecipeExtension(Extension):
    def extendMarkdown(self, md):
        # after the built-in postprocessors (raw HTML at 30, entities at 20)
        md.postprocessors.register(RecipePostprocessor(md), "recipes", 5)


def makeExtension(**kwargs):
    return RecipeExtension(**kwargs)
