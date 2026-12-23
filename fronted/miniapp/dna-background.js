(() => {
  function initDnaBackground() {
    if (document.getElementById("dna-background-global")) return;

    const host = document.getElementById("site-root");
    if (!host) return;
    const layer = document.createElement("div");
    layer.id = "dna-background-global";
    layer.setAttribute("aria-hidden", "true");
    host.append(layer);

    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const pointer = { x: 0, y: 0, active: false };
    const visible = new Set();
    const motifs = new Map();
    const tau = 2 * Math.PI;
    let frame = 0, last = 0, time = 0, mobile = false;

    // A cross-section is projected onto two rails, half a turn apart.
    // The normal to the curved axis keeps the rungs perpendicular to it.
    function paint(m) {
      const { ctx, size, length: L, phase, turns } = m;
      const pixels = Math.round(size * Math.min(devicePixelRatio || 1, 2));
      if (m.canvas.width !== pixels || m.canvas.height !== pixels) {
        m.canvas.width = m.canvas.height = pixels;
        ctx.setTransform(pixels / size, 0, 0, pixels / size, 0, 0);
      }
      const radius = L * 0.112;
      const spin = phase + time * m.speed;
      const tilt = m.angle + 0.055 * Math.sin(time * 0.29 + phase);
      const bend = L * (0.045 + 0.018 * Math.sin(time * 0.45 + phase));
      const weight = Math.max(0.72, Math.min(1.32, L / 215));
      const samples = Math.ceil(turns * 40);
      const depthStep = tau * turns;

      function point(u, side) {
        const a = spin + u * depthStep;
        const z = side * Math.sin(a);
        const slope = bend * Math.PI * Math.cos(Math.PI * u) / L;
        const dx = side * radius * Math.cos(a) / Math.hypot(1, slope);
        return {
          x: bend * (Math.sin(Math.PI * u) - 0.5) + dx,
          y: L * (u - 0.5) - dx * slope,
          z
        };
      }

      ctx.clearRect(0, 0, size, size);
      ctx.save();
      ctx.translate(
        size / 2 + Math.sin(time * 0.31 + phase) * 7 + m.dx,
        size / 2 + Math.cos(time * 0.25 + phase) * 9 + m.dy
      );
      ctx.rotate(tilt);
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      // Split at the depth changes, so the front strand always crosses on top.
      function rails(front) {
        for (const side of [-1, 1]) {
          const step = 1 / (turns * 2);
          let end = (Math.floor(spin / Math.PI) + 1 - spin / Math.PI) * step;
          for (let u = 0; u < 1; u = end, end += step) {
            const stop = Math.min(1, end);
            if ((point((u + stop) / 2, side).z > 0) !== front) continue;
            const a = point(u, side);
            const b = point(stop, side);
            const gradient = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
            gradient.addColorStop(0, front ? "#8952b6" : "#b79ad9");
            gradient.addColorStop(0.5, front ? "#54257e" : "#c3a1e1");
            gradient.addColorStop(1, front ? "#905cba" : "#a786cb");
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            const n = Math.ceil((stop - u) * samples);
            for (let i = 1; i <= n; i++) {
              const p = point(u + (stop - u) * i / n, side);
              ctx.lineTo(p.x, p.y);
            }
            ctx.lineWidth = (front ? 4.2 : 2.8) * weight;
            ctx.strokeStyle = gradient;
            ctx.stroke();
          }
        }
      }

      rails(false);
      const pairs = Math.round(turns * 11);
      ctx.lineWidth = 1.65 * weight;
      ctx.strokeStyle = "#8954b4";
      ctx.beginPath();
      for (let i = 0; i < pairs; i++) {
        const u = (i + 0.5) / pairs;
        const a = point(u, -1), b = point(u, 1);
        if (Math.abs(a.x - b.x) < 4) continue;
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
      }
      ctx.stroke();
      rails(true);
      ctx.restore();
    }

    function render(dt) {
      const follow = pointer.active && !reduced.matches;
      const ease = 1 - Math.exp(-7 * dt);
      for (const m of visible) {
        let x = 0, y = 0, glow = 0;
        if (follow) {
          const box = m.canvas.getBoundingClientRect();
          const dx = pointer.x - box.left - box.width / 2;
          const dy = pointer.y - box.top - box.height / 2;
          const t = Math.max(0, 1 - Math.hypot(dx, dy) / 210);
          glow = t * t * (3 - 2 * t);
          x = dx * 0.24 * glow;
          y = dy * 0.24 * glow;
        }
        m.dx += (x - m.dx) * ease;
        m.dy += (y - m.dy) * ease;
        m.glow += (glow - m.glow) * ease;
        m.canvas.style.opacity = String(m.alpha + 0.1 * m.glow);
        paint(m);
      }
    }

    function tick(now) {
      frame = 0;
      if (!visible.size || document.hidden || reduced.matches) return;
      if (!last || now - last >= (mobile ? 32 : 23)) {
        const dt = last ? Math.min((now - last) / 1000, 0.06) : 0;
        time += dt;
        last = now;
        render(dt);
      }
      frame = requestAnimationFrame(tick);
    }

    function sync() {
      if (document.hidden || reduced.matches || !visible.size) {
        cancelAnimationFrame(frame);
        frame = last = 0;
        if (reduced.matches && !document.hidden) {
          for (const m of visible) m.dx = m.dy = m.glow = 0;
          render(0);
        }
      } else if (!frame) {
        frame = requestAnimationFrame(tick);
      }
    }

    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const m = motifs.get(entry.target);
        if (!m) continue;
        if (entry.isIntersecting) visible.add(m);
        else if (visible.delete(m)) {
          // Retain the CSS box, release the offscreen pixel buffer.
          m.canvas.width = m.canvas.height = 1;
        }
      }
      sync();
    }, { rootMargin: "120px 0px" });

    function layout() {
      const width = layer.clientWidth;
      const height = layer.clientHeight;
      if (!width || !height) return;
      mobile = width < 640;
      const previous = [...motifs.values()];
      let count = 0;

      // Coordinates remain attached to the document when the viewport moves.
      function place(x, y, length, angle, alpha, seed) {
        let m = previous[count++];
        if (!m) {
          const canvas = document.createElement("canvas");
          canvas.width = canvas.height = 1;
          const ctx = canvas.getContext("2d");
          if (!ctx) return;
          m = { canvas, ctx, dx: 0, dy: 0, glow: 0 };
          layer.append(canvas);
          motifs.set(canvas, m);
          observer.observe(canvas);
        }
        const size = Math.ceil(length * 1.12 + 54);
        Object.assign(m, {
          length, angle, size, alpha, phase: seed * 2.39996,
          speed: 0.30 + 0.035 * (seed % 5),
          turns: length >= 205 ? 2.25 : 1.75
        });
        const canvas = m.canvas;
        Object.assign(canvas.style, {
          left: x + "px", top: y + "px", width: size + "px",
          height: size + "px", opacity: String(alpha)
        });
      }

      const hero = host.querySelector(".hero");
      let start = 0;
      if (hero) {
        const top = hero.getBoundingClientRect().top - layer.getBoundingClientRect().top;
        start = top + hero.offsetHeight;
      }
      const step = mobile ? 228 : 345;
      for (let row = 0; start + step * (row + 0.35) < height; row++) {
        const y = start + step * (row + 0.44);
        const side = row % 2;
        const edge = mobile ? width * 0.125 : Math.max(74, (width - 1160) * 0.25);
        place(side ? width - edge : edge, y,
          mobile ? 130 + row % 3 * 12 : 196 + row % 3 * 20,
          side ? 0.30 : -0.33, mobile ? 0.25 : 0.36, row * 3 + 4);
        if (!mobile && y + 100 < height) {
          place(side ? edge * 1.28 : width - edge * 1.28, y + 100,
            136 + row % 3 * 13, side ? 0.49 : -0.54, 0.26, row * 3 + 5);
          if (width > 990) place(width * [0.39, 0.64, 0.25, 0.55][row % 4],
            y - 30, 148, side ? -0.68 : 0.56, 0.16, row * 3 + 6);
        }
      }

      for (const m of previous.slice(count)) {
        observer.unobserve(m.canvas);
        visible.delete(m);
        motifs.delete(m.canvas);
        m.canvas.remove();
      }
      sync();
    }

    window.addEventListener("pointermove", event => {
      pointer.active = event.pointerType !== "touch";
      pointer.x = event.clientX;
      pointer.y = event.clientY;
    }, { passive: true });
    function resetPointer() { pointer.active = false; }
    document.documentElement.addEventListener("pointerleave", resetPointer);
    window.addEventListener("blur", resetPointer);
    document.addEventListener("visibilitychange", () => { resetPointer(); sync(); });
    reduced.addEventListener("change", sync);
    const sizes = new ResizeObserver(layout);
    sizes.observe(host);
    const hero = host.querySelector(".hero");
    if (hero) sizes.observe(hero);
    window.addEventListener("resize", layout, { passive: true });
    layout();
  }

  initDnaBackground();
})();
