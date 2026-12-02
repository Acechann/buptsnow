import { config } from './config.js';
import { SnowflakeRenderer } from './snowflake.js';

const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const spriteCache = new Map();

function artwork(item) {
  if (spriteCache.has(item.id)) return spriteCache.get(item.id);
  const img = new Image();
  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(SnowflakeRenderer.svg(item, 128));
  spriteCache.set(item.id, img);
  if (spriteCache.size > 128) spriteCache.delete(spriteCache.keys().next().value);
  return img;
}

export function createSnow(canvas, { background = false, select } = {}) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return { setWorks() {}, setActive() {}, destroy() {} };
  let width = 1;
  let height = 1;
  let frame = 0;
  let last = 0;
  let slowFrames = 0;
  let active = true;
  let works = [];
  let particles = [];
  let cap = navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4 ? 20 : config.maxFlakes;
  const dots = background ? 52 : 22;

  function recast(particle, scattered = false) {
    particle.x = Math.random();
    particle.y = scattered ? Math.random() * height : -95;
    const sizeScale = Math.max(.72, Math.min(1, width / 520));
    particle.size = particle.item ? (27 + Math.random() * 53) * sizeScale : 0.65 + Math.random() * 1.75;
    particle.speed = particle.item ? 14 + Math.random() * 24 : 9 + Math.random() * 16;
    particle.angle = Math.random() * Math.PI * 2;
    particle.alpha = particle.item ? 0.36 + Math.random() * 0.55 : 0.21 + Math.random() * 0.49;
  }

  function reset() {
    const sceneLimit = width < 440 ? Math.min(cap, 20) : cap;
    const displayed = works.slice(0, reduced.matches ? 12 : sceneLimit);
    particles = [...Array.from({ length: dots }, () => ({})),
      ...displayed.map(item => ({ item, image: artwork(item) }))];
    particles.forEach(particle => recast(particle, true));
    particles.slice(dots).forEach((particle, index) => {
      const columns = Math.ceil(Math.sqrt(displayed.length * Math.min(2, width / height)));
      const rows = Math.ceil(displayed.length / columns);
      particle.x = (index % columns + 0.24 + Math.random() * 0.52) / columns;
      particle.y = (Math.floor(index / columns) + 0.2 + Math.random() * 0.6) / rows * height * 0.84;
    });
  }

  function draw(time = 0) {
    const elapsed = last && time ? time - last : 0;
    const dt = Math.min(elapsed / 1000, 0.05);
    last = time;
    if (elapsed > 33 && works.length > 20 && cap > 20 && ++slowFrames > 35) {
      cap = 20;
      particles.length = dots + cap;
    } else if (elapsed <= 33 && slowFrames > 0) slowFrames--;
    ctx.clearRect(0, 0, width, height);
    for (const p of particles) {
      p.y += p.speed * dt;
      if (p.y > height + p.size) {
        if (p.item && works.length) {
          p.item = works[Math.floor(Math.random() * works.length)];
          p.image = artwork(p.item);
        }
        recast(p);
      }
      p.angle += dt * 0.12;
      p.screenX = p.x * width + Math.sin(p.y / 66 + p.angle) * 11;
      ctx.globalAlpha = p.alpha;
      if (p.item && p.image.complete && p.image.naturalWidth) {
        ctx.save();
        ctx.translate(p.screenX, p.y);
        ctx.rotate(p.angle);
        ctx.drawImage(p.image, -p.size / 2, -p.size / 2, p.size, p.size);
        ctx.restore();
      } else if (!p.item) {
        ctx.fillStyle = '#c6e4ff';
        ctx.beginPath();
        ctx.arc(p.screenX, p.y, p.size, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.globalAlpha = 1;
  }

  function tick(time) {
    draw(time);
    frame = requestAnimationFrame(tick);
  }

  function sync() {
    cancelAnimationFrame(frame);
    last = 0;
    if (!active || document.hidden) return;
    draw();
    if (reduced.matches) {
      const images = particles.filter(p => p.image).map(p => p.image.decode().catch(() => {}));
      Promise.all(images).then(() => {
        if (!destroyed && active && !document.hidden && reduced.matches) draw();
      });
    } else frame = requestAnimationFrame(tick);
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    width = Math.max(1, rect.width);
    height = Math.max(1, rect.height);
    const scale = Math.min(devicePixelRatio || 1, 1.6);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    reset();
    sync();
  }

  function hit(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    let candidate;
    let closest = Infinity;
    for (const particle of particles) {
      if (!particle.item || !particle.image.naturalWidth) continue;
      const distance = Math.hypot(particle.screenX - x, particle.y - y);
      if (distance <= Math.max(22, particle.size / 2) && distance < closest) {
        candidate = particle;
        closest = distance;
      }
    }
    if (candidate) select?.(candidate.item.id, canvas);
  }

  let destroyed = false;
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  const changeMotion = () => { reset(); sync(); };
  reduced.addEventListener('change', changeMotion);
  document.addEventListener('visibilitychange', sync);
  canvas.addEventListener('click', hit);
  resize();
  return {
    setActive(value) {
      active = value;
      if (active) resize();
      else sync();
    },
    setWorks(items) {
      works = items;
      reset();
      sync();
    },
    destroy() {
      destroyed = true;
      cancelAnimationFrame(frame);
      observer.disconnect();
      reduced.removeEventListener('change', changeMotion);
      document.removeEventListener('visibilitychange', sync);
      canvas.removeEventListener('click', hit);
    },
  };
}

export const ambientSnow = canvas => createSnow(canvas, { background: true });

