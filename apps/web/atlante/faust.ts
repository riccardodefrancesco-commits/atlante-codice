/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** Faust, Zeta3's dog: six squares (4 x 3), the head up on the right. When a task is closed and everything is in
 * order, the big Faust runs along the bottom of the screen, jumps with twenty confetti, wags and runs off behind the
 * notice (docs/proposta-chiudere-e-duplicare.md, "Faust grande", approved by Rick on 29 October 2026).
 *
 * Atlante must stay fast (Rick, 29 October): no libraries, no videos or images. Every frame is computed from the
 * time with requestAnimationFrame and only `transform` (and the opacity of the confetti) changes, so the browser
 * never lays out the page again; after 2 seconds everything is taken out of the page. It starts only when the closing
 * is already saved, never when the browser tab is not in front, and never with "less motion" asked on the computer.
 * Reference code: design-system/prototipi/chiudere-duplicare-prototipo.html (creaFaust, creaCoriandoli, faustGrande). */

/** The six squares: head (3,0), body (0..2,1), back leg (0,2), front leg (2,2). */
export const FAUST_PIXELS: ReadonlyArray<readonly [number, number]> = [
  [3, 0],
  [0, 1],
  [1, 1],
  [2, 1],
  [0, 2],
  [2, 2],
];

/** Zeta3's colors for the confetti: coral, yellow, violet, lilac. */
export const ZETA3_COLORS = ["#EC5F56", "#D7DA00", "#65519D", "#7C80DF"] as const;
export const FAUST_DARK = "#111118";
export const FAUST_LIGHT = "#FFFFFF";

/** Faust is black in the light theme and white in the dark one. */
export function faustColor(): string {
  const theme = typeof document === "undefined" ? "" : (document.documentElement.dataset.theme ?? "");
  return theme.startsWith("dark") ? FAUST_LIGHT : FAUST_DARK;
}

export function prefersLessMotion(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** The run starts 120 ms after the notice and lasts 2 seconds; then nothing of Faust is left in the page. */
export const FAUST_DELAY = 120;
export const FAUST_DURATION = 2000;

const ease = {
  outCubic: (x: number) => 1 - Math.pow(1 - x, 3),
  inCubic: (x: number) => x * x * x,
  inOutSine: (x: number) => -(Math.cos(Math.PI * x) - 1) / 2,
};
const part = (t: number, from: number, to: number) => Math.max(0, Math.min(1, (t - from) / (to - from)));

export type TFaustPose = {
  /** Where Faust is: left edge, and how high above the ground (negative is up). */
  x: number;
  y: number;
  /** The head and the legs lifted, in px; the squash of the jump. */
  head: number;
  back: number;
  front: number;
  sx: number;
  sy: number;
};

export type TFaustPath = { u: number; from: number; stop: number; to: number };

/** The pose at the millisecond `t` of the run: in (700 ms, slowing down before the notice), crouch (120), jump of
 * 84 px (420), landing (100), wag (120), off to the right (540). The step of the run depends on the way done, so the
 * legs do not slide. A pure function: the same `t` gives the same frame. */
export function faustPose(t: number, path: TFaustPath, jump = 84): TFaustPose {
  const { u, from, stop, to } = path;
  const step = 1.7 * u;
  const run = (x: number, strength: number) => {
    const phase = (x / step) * Math.PI;
    return {
      y: -Math.abs(Math.sin(phase)) * 0.35 * u * strength,
      back: Math.max(0, Math.sin(phase)) * 0.5 * u * strength,
      front: Math.max(0, -Math.sin(phase)) * 0.5 * u * strength,
      head: Math.abs(Math.cos(phase)) * 0.12 * u * strength,
    };
  };
  const pose: TFaustPose = { x: stop, y: 0, head: 0, back: 0, front: 0, sx: 1, sy: 1 };
  if (t < 700) {
    const p = ease.outCubic(part(t, 0, 700));
    pose.x = from + (stop - from) * p;
    Object.assign(pose, run(pose.x, 0.35 + 0.65 * (1 - p)));
  } else if (t < 820) {
    const c = ease.inOutSine(part(t, 700, 820));
    pose.sy = 1 - 0.16 * c;
    pose.sx = 1 + 0.08 * c;
  } else if (t < 1240) {
    const s = part(t, 820, 1240);
    pose.y = -jump * 4 * s * (1 - s);
    pose.sy = 1 + 0.1 * Math.cos(Math.PI * s) * (s < 0.5 ? 1 : 0.5);
    pose.sx = 1 / Math.sqrt(pose.sy);
    pose.back = pose.front = 0.4 * u;
    pose.head = 0.3 * u * Math.max(0, Math.sin((2 * Math.PI * (t - 820)) / 170));
  } else if (t < 1340) {
    const q = Math.sin(Math.PI * part(t, 1240, 1340));
    pose.sy = 1 - 0.14 * q;
    pose.sx = 1 + 0.08 * q;
  } else if (t < 1460) {
    pose.head = 0.3 * u * Math.max(0, Math.sin((2 * Math.PI * (t - 1340)) / 140));
  } else {
    const s = ease.inCubic(part(t, 1460, 2000));
    pose.x = stop + (to - stop) * s;
    Object.assign(pose, run(pose.x, 0.4 + 0.6 * Math.min(1, s * 3)));
  }
  return pose;
}

export type TConfetto = { vx: number; vy: number; side: number; color: string };

/** Twenty square confetti, always the same: they open like a fan, from 7 to 11 px. */
export function makeConfetti(count = 20, spread = 280, sides: [number, number] = [7, 11]): TConfetto[] {
  const [vyMin, vyMax] = [-820, -480];
  return Array.from({ length: count }, (_, k) => {
    const a = (k / count) * 2 - 1;
    return {
      vx: a * spread * (0.6 + (0.4 * ((k * 13) % 7)) / 6),
      vy: vyMin + (vyMax - vyMin) * (((k * 5) % 9) / 8),
      side: sides[0] + ((k * 7) % (sides[1] - sides[0] + 1)),
      color: ZETA3_COLORS[k % 4],
    };
  });
}

/** Where a confetto is at the millisecond `t` of its life (with gravity) and how visible: gone after `life` ms. */
export function confettoAt(
  c: TConfetto,
  t: number,
  life = 1100,
  gravity = 1700
): { dx: number; dy: number; o: number } {
  if (t < 0) return { dx: 0, dy: 0, o: 0 };
  const s = t / 1000;
  const o = t < 60 ? t / 60 : Math.max(0, 1 - Math.max(0, t - life * 0.6) / (life * 0.4));
  return { dx: c.vx * s, dy: c.vy * s + 0.5 * gravity * s * s, o };
}

const SVG_NS = "http://www.w3.org/2000/svg";

/** The markup of a still Faust, for the notice (24 x 18 px with u = 6). */
export function faustSvgMarkup(u: number, color: string): string {
  const rects = FAUST_PIXELS.map(
    ([x, y]) => `<rect x="${x * u}" y="${y * u}" width="${u}" height="${u}" fill="${color}"/>`
  ).join("");
  return `<svg width="${4 * u}" height="${3 * u}" viewBox="0 0 ${4 * u} ${3 * u}" aria-hidden="true">${rects}</svg>`;
}

/** The big Faust: 56 x 42 px on a computer, 40 x 30 px on a phone, where he runs along the bottom above the notice
 * (docs/specifica/13-design-system.md, "Telefono"). `notice` is the notice he stops before and passes behind.
 * Returns a function that stops him and takes him out of the page at once. Nothing happens, and it returns null,
 * when the tab is not in front or "less motion" is on. */
export function runFaust(notice: HTMLElement | null, options: { phone?: boolean } = {}): (() => void) | null {
  if (typeof document === "undefined" || document.visibilityState !== "visible" || prefersLessMotion()) return null;
  const phone = !!options.phone;
  const u = phone ? 10 : 14;
  const color = faustColor();
  const W = window.innerWidth;
  const H = window.innerHeight;
  // Where the notice ends up: it is still sliding in, so its place without the movement (offsetTop and
  // offsetLeft do not count the transform of the entrance).
  const parent = notice?.offsetParent?.getBoundingClientRect();
  const box =
    notice && parent
      ? { top: parent.top + notice.offsetTop, left: parent.left + notice.offsetLeft }
      : notice?.getBoundingClientRect();
  // Ground: the bottom of the board on a computer, just above the notice on a phone.
  const ground = phone && box ? box.top - 8 : H - 30;
  const stop = phone ? W - 4 * u - 48 : Math.min(W - 380, box ? box.left : W - 380) - 5 * u - 28;
  const path: TFaustPath = { u, from: -5 * u, stop, to: W + 2 * u };

  // A layer under the notice (Plane's notices are above everything): Faust passes behind it.
  const layer = document.createElement("div");
  layer.setAttribute("aria-hidden", "true");
  layer.dataset.atlante = "faust";
  layer.style.cssText = "position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:30;contain:strict";

  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("width", String(4 * u));
  svg.setAttribute("height", String(3 * u));
  svg.style.cssText = "position:absolute;left:0;top:0;overflow:visible;will-change:transform";
  const body = document.createElementNS(SVG_NS, "g");
  svg.appendChild(body);
  const square = (x: number, y: number) => {
    const r = document.createElementNS(SVG_NS, "rect");
    r.setAttribute("x", String(x * u));
    r.setAttribute("y", String(y * u));
    r.setAttribute("width", String(u));
    r.setAttribute("height", String(u));
    r.setAttribute("fill", color);
    r.style.transformBox = "fill-box";
    body.appendChild(r);
    return r;
  };
  const [head, , , , back, front] = FAUST_PIXELS.map(([x, y]) => square(x, y));

  const shadow = document.createElement("div");
  shadow.style.cssText = `position:absolute;left:0;top:0;width:${3.4 * u}px;height:${Math.max(4, u * 0.42)}px;border-radius:50%;background:${color === FAUST_LIGHT ? "#000" : FAUST_DARK};opacity:0;will-change:transform,opacity`;

  const confetti = makeConfetti(20, phone ? 200 : 280, phone ? [6, 9] : [7, 11]);
  const pieces = confetti.map((c) => {
    const d = document.createElement("div");
    d.style.cssText = `position:absolute;left:0;top:0;width:${c.side}px;height:${c.side}px;background:${c.color};opacity:0;will-change:transform,opacity`;
    return d;
  });
  layer.append(shadow, svg, ...pieces);
  document.body.appendChild(layer);

  let frame = 0;
  let done = false;
  const stopRun = () => {
    if (done) return;
    done = true;
    cancelAnimationFrame(frame);
    document.removeEventListener("visibilitychange", onHidden);
    layer.remove();
  };
  const onHidden = () => {
    if (document.visibilityState !== "visible") stopRun();
  };
  document.addEventListener("visibilitychange", onHidden);

  const jump = phone ? 60 : 84;
  const burst = { x: stop + 2 * u, y: ground - 3 * u };
  const start = performance.now() + FAUST_DELAY;
  const draw = (now: number) => {
    const t = Math.max(0, now - start);
    if (t >= FAUST_DURATION) return stopRun();
    const pose = faustPose(t, path, jump);
    head.style.transform = `translate(0px, ${-pose.head}px)`;
    back.style.transform = `translate(0px, ${-pose.back}px)`;
    front.style.transform = `translate(0px, ${-pose.front}px)`;
    body.setAttribute(
      "transform",
      `translate(${2 * u} ${3 * u}) scale(${pose.sx} ${pose.sy}) translate(${-2 * u} ${-3 * u})`
    );
    svg.style.transform = `translate3d(${pose.x}px, ${ground - 3 * u + pose.y}px, 0)`;
    const high = Math.min(1, -pose.y / 90);
    shadow.style.transform = `translate3d(${pose.x + 0.2 * u}px, ${ground - 4}px, 0) scale(${1 - 0.45 * high}, 1)`;
    shadow.style.opacity = String((color === FAUST_LIGHT ? 0.35 : 0.16) * (1 - 0.6 * high));
    confetti.forEach((c, k) => {
      const at = confettoAt(c, t - 860);
      pieces[k].style.transform =
        `translate3d(${burst.x + at.dx - c.side / 2}px, ${burst.y + at.dy - c.side / 2}px, 0)`;
      pieces[k].style.opacity = String(at.o);
    });
    frame = requestAnimationFrame(draw);
  };
  frame = requestAnimationFrame(draw);
  return stopRun;
}
