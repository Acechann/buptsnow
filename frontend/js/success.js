import { api } from './api.js';
import { config } from './config.js';
import { SnowflakeRenderer } from './snowflake.js';
import { load, number, save } from './storage.js';

async function postcard(item) {
  const canvas = document.createElement('canvas');
  canvas.width = 800;
  canvas.height = 1000;
  const ctx = canvas.getContext('2d');
  const image = new Image();
  image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(SnowflakeRenderer.svg(item, 500));
  await image.decode();
  ctx.fillStyle = '#08182F';
  ctx.fillRect(0, 0, 800, 1000);
  ctx.strokeStyle = '#739FC5';
  ctx.strokeRect(40, 40, 720, 920);
  ctx.drawImage(image, 150, 160, 500, 500);
  ctx.fillStyle = '#F5F9FF';
  ctx.textAlign = 'center';
  ctx.font = '58px serif';
  ctx.fillText(config.title, 400, 740);
  ctx.font = '26px sans-serif';
  ctx.fillText(config.subtitle, 400, 805);
  ctx.fillStyle = '#E8CE9C';
  ctx.fillText(`雪花 ${number(item.id)}`, 400, 875);
  return canvas.toDataURL('image/png');
}

export function success(view) {
  const item = load('receipt');
  if (!item) {
    view.innerHTML = '<section class="shell internal receipt"><h1>寄一片雪给邮园</h1><a class="button primary" href="#/create">创造我的雪花</a></section>';
    return;
  }
  const controller = new AbortController();
  const animate = load('animate-id') === item.id && !matchMedia('(prefers-reduced-motion: reduce)').matches;
  save('animate-id', null);
  view.innerHTML = `
    <section class="shell internal receipt">
      <div class="arrival panel" ${animate ? '' : 'hidden'}>
        <div class="arrival-crystal">${SnowflakeRenderer.svg(item, 170)}</div>
        <h1>你的雪花，正在落进邮园。</h1>
        <button class="button secondary compact" data-skip>跳过动画</button>
      </div>
      <div class="receipt-card panel" ${animate ? 'hidden' : ''}>
        <p class="eyebrow"><span></span>冬日来信 · 已送达</p>
        <div class="receipt-crystal">${SnowflakeRenderer.svg(item, 148)}</div>
        <h1>你的雪花已落进邮园</h1>
        <p>你为这个冬天，添上了一片独一无二的雪。</p>
        <p class="ticket">雪花 ${number(item.id)}</p>
        <p class="count-line" role="status">已有 <strong data-count>—</strong> 片雪花落进邮园</p>
        <button class="text-button" data-retry hidden>重试统计</button>
        <div class="actions">
          <a class="button primary" href="#/gallery">去看我们的雪</a>
          ${config.allowRecreate ? '<a class="button secondary" href="#/create">再创造一片</a>' : ''}
          <a class="text-button" href="#/home">返回首页</a>
        </div>
        ${config.enablePostcard ? '<button class="text-button" data-save>保存我的冬日明信片</button><div data-postcard></div>' : ''}
      </div>
    </section>`;
  const arrival = view.querySelector('.arrival');
  const card = view.querySelector('.receipt-card');
  const count = card.querySelector('[data-count]');
  const retry = card.querySelector('[data-retry]');
  async function stats() {
    retry.hidden = true;
    try {
      count.textContent = (await api.stats(controller.signal)).total_snowflakes.toLocaleString('zh-CN');
    } catch {
      if (!controller.signal.aborted) retry.hidden = false;
    }
  }
  function reveal() {
    clearTimeout(timer);
    arrival.hidden = true;
    card.hidden = false;
    const title = card.querySelector('h1');
    title.tabIndex = -1;
    title.focus({ preventScroll: true });
  }
  const timer = animate ? setTimeout(reveal, 2500) : null;
  arrival.querySelector('[data-skip]').addEventListener('click', reveal);
  retry.addEventListener('click', stats);
  card.querySelector('[data-save]')?.addEventListener('click', async event => {
    const button = event.currentTarget;
    const target = card.querySelector('[data-postcard]');
    button.disabled = true;
    try {
      const url = await postcard(item);
      const img = new Image();
      img.src = url;
      img.alt = '我的冬日明信片';
      const download = document.createElement('a');
      download.href = url;
      download.download = 'snowfall-bupt.png';
      download.textContent = '下载明信片，也可长按图片保存';
      target.replaceChildren(img, download);
    } catch {
      target.textContent = '未能生成明信片，请重试。';
    } finally {
      button.disabled = false;
    }
  });
  stats();
  return () => { clearTimeout(timer); controller.abort(); };
}

