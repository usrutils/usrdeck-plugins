#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Rolls dice on keys, and for pages that ask with usrdeck.plugins.dice.roll(6)."""

import json
import random
import sys

shown = {}


def send(kind, **values):
    # Without flush, Python keeps the line back.
    print(json.dumps({"type": kind, **values}), flush=True)


def draw(item, text):
    area = {"x": 0, "y": 0, "width": shown[item]["width"], "height": shown[item]["height"]}
    shape = {
        "type": "text",
        "area": area,
        "text": text,
        "size": area["height"] * 0.45,
        "color": "#ffffff",
        "bold": True,
        "align": "center",
    }
    send("draw", item=item, drawing={"shapes": [shape]})


def roll(sides):
    number = random.randint(1, sides)
    # Everybody who listens hears it, whoever rolled.
    send("emit", name="rolled", **{"with": number})
    return number


def answer(question):
    # A page can send anything, so look at it first.
    sides = question.get("with") or 6
    if question["name"] != "roll":
        result = {"error": "Dice only has roll"}
    elif type(sides) is not int or not 2 <= sides <= 100:
        result = {"error": "A die has 2 to 100 sides"}
    else:
        result = {"ok": roll(sides)}
    send("answer", id=question["id"], result=result)


def handle(message):
    kind, item = message["type"], message.get("item")
    if kind == "ask":
        answer(message)
    elif kind == "show":
        shown[item] = message
        draw(item, "?")
    elif kind == "hide":
        shown.pop(item, None)
    elif kind == "settings":
        shown[item]["settings"] = message["settings"]
    elif kind in ("key-down", "tap"):
        settings = shown[item]["settings"] or {}
        draw(item, str(roll(int(settings.get("sides", 6)))))


sys.stdin.reconfigure(encoding="utf-8")
for line in sys.stdin:
    handle(json.loads(line))
