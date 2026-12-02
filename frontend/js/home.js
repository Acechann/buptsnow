import { api } from './api.js';
import { config } from './config.js';
import { heroFlake, SnowflakeRenderer } from './snowflake.js';

export function home(view) {
  view.innerHTML = `
    <section class="hero shell" aria-labelledby="home-title">
      <div class="hero-copy">
        <p class="eyebrow"><span></span>北京邮电大学 · 冬日共创计划</p>
        <h1 id="home-title">${config.title}</h1>
        <p class="hero-subtitle">${config.subtitle}</p>
        <p class="hero-intro">${config.intro}</p>
        <div class="actions">
          <a class="button primary" href="#/create"><img src="/assets/icons/mark.svg" alt="">创造我的雪花</a>
          <a class="button secondary" href="#/gallery">去看邮园的雪</a>
        </div>
        <div class="hero-count">
          <span class="count-star" aria-hidden="true">✧</span>
          <p role="status" aria-live="polite">已有 <strong data-count>—</strong> 片雪花落进邮园</p>
          <button class="text-button" data-retry hidden>重试</button>
        </div>
      </div>
      <div class="hero-art" aria-hidden="true">
        <div class="orbit orbit-outer"></div><div class="orbit orbit-inner"></div>
        <span class="sparkle one">✧</span><span class="sparkle two">✦</span><span class="sparkle three">✧</span>
        <div class="hero-crystal">${SnowflakeRenderer.svg(heroFlake, 330)}</div>
        <div class="postmark"><span>北京邮电大学</span><svg viewBox="0 0 28 20" width="26" height="18"><path d="M1 1h26v18H1zM1 2l13 10L27 2" fill="none" stroke="currentColor"/></svg><span>冬日邮局</span></div>
      </div>
    </section>
    <div class="home-landscape" aria-hidden="true"><img src="/assets/campus.svg" alt=""></div>`;

  const controller = new AbortController();
  const count = view.querySelector('[data-count]');
  const retry = view.querySelector('[data-retry]');
  async function refresh() {
    retry.hidden = true;
    try {
      const stats = await api.stats(controller.signal);
      count.textContent = stats.total_snowflakes.toLocaleString('zh-CN');
    } catch {
      if (!controller.signal.aborted) retry.hidden = false;
    }
  }
  retry.addEventListener('click', refresh);
  refresh();
  return () => controller.abort();
}

