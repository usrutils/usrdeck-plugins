// SPDX-FileCopyrightText: 2026 usrutils
// SPDX-License-Identifier: MIT

// The time between two new moons is always counted as the average here. The real one is a few
// hours longer or shorter, so the picture can be up to about half a day off.
const MONTH = 29.530588853;
const A_NEW_MOON = Date.UTC(2000, 0, 6, 18, 14);
const RADIUS = 42;
const NAMES = [
  "New moon", "Waxing crescent", "First quarter", "Waxing gibbous",
  "Full moon", "Waning gibbous", "Last quarter", "Waning crescent",
];

/** 0 is the new moon, 0.5 the full moon. */
function phaseAt(time) {
  const days = (time - A_NEW_MOON) / 86_400_000;
  return (((days / MONTH) % 1) + 1) % 1;
}

/** The lit part: half a circle on one side, and half an ellipse as the border to the dark. */
function shape(phase) {
  const isWaxing = phase < 0.5;
  const border = Math.cos(2 * Math.PI * phase) * RADIUS;
  const outside = isWaxing ? 1 : 0;
  const inside = (border > 0) === isWaxing ? 0 : 1;
  return `M0 ${-RADIUS} A${RADIUS} ${RADIUS} 0 0 ${outside} 0 ${RADIUS}` +
    ` A${Math.abs(border)} ${RADIUS} 0 0 ${inside} 0 ${-RADIUS}Z`;
}

function draw() {
  const { south } = usrdeck.settings;
  const color = CSS.supports("color", usrdeck.settings.color) ? usrdeck.settings.color : "#f1e9d2";
  const phase = phaseAt(Date.now());
  const lit = Math.round(((1 - Math.cos(2 * Math.PI * phase)) / 2) * 100);
  const light = document.getElementById("light");
  light.setAttribute("d", shape(phase));
  light.setAttribute("transform", south === true ? "rotate(180)" : "");
  document.body.style.setProperty("--color", color);
  document.getElementById("name").textContent = NAMES[Math.round(phase * 8) % 8];
  document.getElementById("part").textContent = `${lit} % lit`;
}

usrdeck.on("settings", draw);
setInterval(draw, 10 * 60 * 1000);
draw();
