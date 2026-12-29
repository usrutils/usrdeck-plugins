#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Rolls dice on keys, and for pages that ask with usrdeck.plugins.dice.roll(6)."""

import json
import random
import sys

shown = {}
SIDES = 6


def send(kind, **values):
    # Without flush, Python keeps the line back.
    print(json.dumps({"type": kind, **values}), flush=True)


def draw(item):
    area = {"x": 0, "y": 0, "width": shown[item]["width"], "height": shown[item]["height"]}
    shape = {
        "type": "text",
        "area": area,
        "text": shown[item]["text"],
        "size": min(area["width"], area["height"]) * 0.45,
        "color": "#ffffff",
        "bold": True,
        "align": "center",
    }
    send("draw", item=item, drawing={"shapes": [shape]})


def is_die(sides):
    return type(sides) is int and 2 <= sides <= 100


def sides_of(item):
    """A profile can come from somewhere else and have anything in it."""
    settings = shown[item]["settings"]
    sides = settings.get("sides") if isinstance(settings, dict) else None
    if isinstance(sides, float) and sides.is_integer():
        sides = int(sides)
    return sides if is_die(sides) else SIDES


def roll(sides):
    number = random.randint(1, sides)
    # Everybody who listens hears it, whoever rolled.
    send("emit", name="rolled", **{"with": number})
    return number


def answer(question):
    # A page can send anything, so look at it first.
    sides = question.get("with")
    if sides is None:
        sides = SIDES
    if question["name"] != "roll":
        result = {"error": "Dice only has roll"}
    elif not is_die(sides):
        result = {"error": "A die has 2 to 100 sides"}
    else:
        result = {"ok": roll(sides)}
    send("answer", id=question["id"], result=result)


def handle(message):
    kind, item = message["type"], message.get("item")
    if kind == "ask":
        answer(message)
    elif kind == "show":
        # It comes again when the item moves or gets a title. Then the number stays.
        shown[item] = {**message, "text": shown.get(item, {}).get("text", "?")}
        draw(item)
    elif kind == "hide":
        shown.pop(item, None)
    elif item not in shown:
        pass  # Something about all items, or about one that is gone
    elif kind == "settings":
        shown[item]["settings"] = message["settings"]
    elif kind in ("key-down", "tap"):
        shown[item]["text"] = str(roll(sides_of(item)))
        draw(item)


sys.stdin.reconfigure(encoding="utf-8")
for line in sys.stdin:
    handle(json.loads(line))
