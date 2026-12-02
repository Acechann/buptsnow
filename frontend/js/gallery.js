import { api } from './api.js';
import { config, snowflakeColor } from './config.js';
import { createSnow } from './snowfall.js';
import { SnowflakeRenderer } from './snowflake.js';
import { beijing, load, number, save } from './storage.js';

export function gallery(view) {
  const mine = load('mine');
  const controller = new AbortController();
  let mode = load('gallery-mode') === 'exhibit' ? 'exhibit' : 'scene';
  let order = 'latest';
  let cursor = null;
  let poll;
  let sceneRequest;
  let gridRequest;
  let detailRequest;
  let currentDetailTrigger;
  let retryGrid;
  view.innerHTML = `
    <section class="shell internal gallery">
      <div class="page-heading">
        <p class="eyebrow"><span></span>冬日公开作品墙</p>
        <h1>邮园的雪</h1><p>每一片雪，都是我们共同写给冬天的信。</p>
        <p class="count-line" role="status">已有 <strong data-count>—</strong> 片雪花落进邮园</p>
      </div>
      <div class="gallery-tools">
        <div class="segmented" aria-label="作品墙展示模式">
          <button data-mode="scene">动态雪景</button><button data-mode="exhibit">雪花展览</button>
        </div>
        ${mine ? '<button class="button secondary compact" data-mine>找到我的雪花</button>' : ''}
      </div>
      <p class="notice error" role="status" data-detail-error hidden></p>
      <p class="notice" data-shared-error hidden><span>暂时无法更新雪花。</span> <button class="text-button" data-refresh>重试</button></p>
      <section data-scene class="snow-scene panel" aria-label="动态雪景">
        <canvas aria-label="真实作品雪花。也可在雪花展览中浏览它们。"></canvas>
        <p class="scene-hint" data-hint hidden>轻触雪花查看作品</p>
        <div class="empty-state" data-scene-empty hidden><p>第一片雪，等你寄来。</p><a class="button primary" href="#/create">创造我的雪花</a></div>
      </section>
      <section data-exhibit aria-label="雪花展览" hidden>
        <div class="exhibit-toolbar">
          <div class="segmented compact" aria-label="浏览顺序"><button data-order="latest">最新创作</button><button data-order="random">随机浏览</button></div>
        </div>
        <p class="notice" role="status" data-grid-status></p>
        <div class="exhibit-grid" data-grid></div>
        <div class="pager"><button class="button secondary" data-more hidden>加载更多</button></div>
      </section>
      <dialog class="detail panel" aria-labelledby="detail-title">
        <button class="button secondary compact close-dialog" data-close aria-label="关闭作品详情">关闭</button>
        <div data-detail-body></div>
      </dialog>
    </section>`;

  const q = selector => view.querySelector(selector);
  const scene = q('[data-scene]');
  const exhibit = q('[data-exhibit]');
  const canvas = q('canvas');
  const grid = q('[data-grid]');
  const more = q('[data-more]');
  const count = q('[data-count]');
  const sharedError = q('[data-shared-error]');
  const gridStatus = q('[data-grid-status]');
  const detailError = q('[data-detail-error]');
  const dialog = q('dialog');
  const snowfall = createSnow(canvas, { select: showDetail });

  function setPressed(attribute, value) {
    view.querySelectorAll(`[data-${attribute}]`).forEach(button => {
      button.setAttribute('aria-pressed', button.dataset[attribute] === value);
    });
  }

  async function refreshScene() {
    if (document.hidden) return;
    sceneRequest?.abort();
    const task = new AbortController();
    sceneRequest = task;
    const requests = [api.stats(task.signal)];
    if (mode === 'scene') requests.push(api.listing({ mode: 'random', limit: 40 }, task.signal));
    const [stats, sample] = await Promise.allSettled(requests);
    if (task.signal.aborted) return;
    sharedError.hidden = [stats, sample].every(result => !result || result.status === 'fulfilled');
    if (stats.status === 'fulfilled') count.textContent = stats.value.total_snowflakes.toLocaleString('zh-CN');
    if (sample?.status === 'fulfilled') {
      snowfall.setWorks(sample.value.items);
      q('[data-hint]').hidden = !sample.value.items.length;
      q('[data-scene-empty]').hidden = Boolean(sample.value.items.length);
    }
  }

  function schedule() {
    clearInterval(poll);
    if (document.hidden) {
      sceneRequest?.abort();
      return;
    }
    refreshScene();
    poll = setInterval(refreshScene, config.galleryInterval);
  }

  async function loadGrid(reset = true) {
    gridRequest?.abort();
    const task = new AbortController();
    gridRequest = task;
    if (reset) {
      cursor = null;
      grid.replaceChildren();
    }
    retryGrid = null;
    more.hidden = true;
    gridStatus.textContent = '正在翻阅冬日来信…';
    try {
      const params = { mode: order, limit: 24 };
      if (cursor && order === 'latest') params.cursor = cursor;
      const result = await api.listing(params, task.signal);
      if (task.signal.aborted) return;
      cursor = result.next_cursor;
      for (const item of result.items) {
        const button = document.createElement('button');
        button.className = 'work-card panel';
        button.dataset.id = item.id;
        button.innerHTML = `<div class="card-art">${SnowflakeRenderer.svg(item, 118)}</div>
          <span class="work-id">${number(item.id)}</span><span class="work-meta">${config.shapes[item.shape]} · ${beijing(item.created_at)}</span>`;
        grid.append(button);
      }
      gridStatus.replaceChildren();
      if (!grid.children.length) {
        const link = document.createElement('a');
        link.href = '#/create';
        link.className = 'text-button';
        link.textContent = '创造第一片雪花';
        gridStatus.append('第一片雪，等你寄来。 ', link);
      }
      more.textContent = order === 'random' ? '换一批雪花' : '加载更多';
      more.hidden = order === 'random' ? !result.items.length : !result.has_more;
    } catch (failure) {
      if (task.signal.aborted) return;
      gridStatus.textContent = failure.message;
      retryGrid = () => loadGrid(reset);
      more.textContent = '重试';
      more.hidden = false;
    }
  }

  async function showDetail(id, trigger, isMine = false) {
    detailRequest?.abort();
    const task = new AbortController();
    detailRequest = task;
    currentDetailTrigger = trigger;
    detailError.hidden = true;
    try {
      const item = await api.detail(id, task.signal);
      if (task.signal.aborted) return;
      q('[data-detail-body]').innerHTML = `
        <div class="detail-art ${isMine ? 'mine-highlight' : ''}">${SnowflakeRenderer.svg(item, 235)}</div>
        <p class="eyebrow">${isMine ? '我的雪花' : '冬日来信'}</p><h2 id="detail-title">雪花 ${number(item.id)}</h2>
        <dl><div><dt>形态</dt><dd>${config.shapes[item.shape]}</dd></div>
        <div><dt>颜色</dt><dd>${snowflakeColor(item)[0]}</dd></div>
        <div><dt>装饰</dt><dd>${config.decorations[item.decoration]}</dd></div>
        <div><dt>时间</dt><dd>${beijing(item.created_at, true)}（北京时间）</dd></div></dl>`;
      if (!dialog.open) dialog.showModal();
    } catch (failure) {
      if (!task.signal.aborted) {
        detailError.textContent = failure.status === 404 ? '这片雪花目前无法公开查看。' : failure.message;
        detailError.hidden = false;
      }
    }
  }

  function changeMode(value) {
    mode = value;
    save('gallery-mode', value);
    scene.hidden = mode !== 'scene';
    exhibit.hidden = mode !== 'exhibit';
    snowfall.setActive(mode === 'scene');
    setPressed('mode', mode);
    setPressed('order', order);
    gridRequest?.abort();
    if (mode === 'exhibit') loadGrid();
    schedule();
  }

  view.querySelectorAll('[data-mode]').forEach(button => button.addEventListener('click', () => {
    if (mode !== button.dataset.mode) changeMode(button.dataset.mode);
  }));
  view.querySelectorAll('[data-order]').forEach(button => button.addEventListener('click', () => {
    order = button.dataset.order;
    setPressed('order', order);
    loadGrid();
  }));
  grid.addEventListener('click', event => {
    const button = event.target.closest('[data-id]');
    if (button) showDetail(button.dataset.id, button);
  });
  q('[data-refresh]').addEventListener('click', refreshScene);
  q('[data-mine]')?.addEventListener('click', event => {
    const card = grid.querySelector(`[data-id="${mine}"]`);
    if (card && mode === 'exhibit') card.classList.add('mine-highlight');
    showDetail(mine, event.currentTarget, true);
  });
  canvas.tabIndex = -1;
  more.addEventListener('click', () => retryGrid ? retryGrid() : loadGrid(order === 'random'));
  q('[data-close]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const { left, right, top, bottom } = dialog.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) dialog.close();
  });
  dialog.addEventListener('close', () => currentDetailTrigger?.focus({ preventScroll: true }));
  document.addEventListener('visibilitychange', schedule, { signal: controller.signal });
  changeMode(mode);
  return () => {
    controller.abort();
    gridRequest?.abort();
    detailRequest?.abort();
    sceneRequest?.abort();
    clearInterval(poll);
    snowfall.destroy();
    if (dialog.open) dialog.close();
  };
}

