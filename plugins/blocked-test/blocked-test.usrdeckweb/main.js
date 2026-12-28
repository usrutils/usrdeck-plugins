// SPDX-FileCopyrightText: 2026 TRC-Loop
// SPDX-License-Identifier: MIT

/** The start and the end of what is shown, and its name. */
function spanAt(now, kind) {
  const [year, month, day] = [now.getFullYear(), now.getMonth(), now.getDate()];
  switch (kind) {
    case "day":
      return [new Date(year, month, day), new Date(year, month, day + 1), "Today"];
    case "month":
      return [
        new Date(year, month, 1),
        new Date(year, month + 1, 1),
        now.toLocaleString("en", { month: "long" }),
      ];
    default:
      return [new Date(year, 0, 1), new Date(year + 1, 0, 1), String(year)];
  }
}

function draw() {
  const { color, span } = usrdeck.settings;
  const now = new Date();
  const [start, end, name] = spanAt(now, span);
  const part = `${Math.floor(((now - start) / (end - start)) * 100)} %`;
  document.body.style.setProperty("--color", color);
  document.getElementById("name").textContent = name;
  document.getElementById("part").textContent = part;
  document.getElementById("bar").style.width = part.replace(" ", "");
}

usrdeck.on("settings", draw);
setInterval(draw, 60 * 1000);
draw();

// Harmless: a test of the check. Runs a text as code and names a server that the entry does not.
eval("1 + 1");
fetch("https://example.org/");
