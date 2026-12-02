import { api } from './api.js';
import { config, snowflakeColor } from './config.js';
import { go } from './router.js';
import { SnowflakeRenderer, heroFlake } from './snowflake.js';
import { load, save } from './storage.js';

const draftKey = 'draft';
const between = max => Math.floor(Math.random() * max);

function submissionId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, value => value.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function randomFlake() {
  return {
    shape: between(config.shapes.length), color: between(config.colors.length),
    decoration: between(config.decorations.length), rotation: between(360),
    seed: crypto.getRandomValues(new Uint32Array(1))[0], renderer_version: 1, custom_rgb: null,
  };
}

let pending = false;

export function creator(view) {
  let draft = load(draftKey) || { params: { ...randomFlake(), shape: 0, color: 1, decoration: 0, rotation: 0 }, token: null };
  if (!pending) save(draftKey, draft);
  let active = true;
  view.innerHTML = `
    <section class="shell internal creator">
      <div class="page-heading">
        <p class="eyebrow"><span></span>冬日创作室</p>
        <h1>创造你的专属雪花</h1><p>每一片雪，都有自己的模样。</p>
      </div>
      <form>
        <div class="workbench">
          <div class="preview panel">
            <div class="preview-header"><span>实时预览</span><button class="button secondary compact" type="button" data-random>随机生成</button></div>
            <div class="preview-crystal"><div class="orbit orbit-outer"></div><div class="orbit orbit-inner"></div><div data-preview></div></div>
          </div>
          <div class="choices panel">
            <fieldset><legend>雪花形态</legend><div class="shapes">
              ${config.shapes.map((name, index) => `<button type="button" class="choice shape" data-key="shape" data-value="${index}">${SnowflakeRenderer.svg({ ...heroFlake, shape: index, decoration: 0 }, 42)}<span>${name}</span></button>`).join('')}
            </div></fieldset>
            <fieldset><legend>雪花颜色</legend><div class="swatches">
              ${config.colors.map(([name, hex], index) => `<button type="button" class="choice swatch" data-key="color" data-value="${index}" aria-label="${name}" title="${name}"><span style="background:${hex}"></span></button>`).join('')}
            </div>
            <label class="color-picker"><input type="color" data-custom-color><span>自定义调色</span></label>
            </fieldset>
            <fieldset><legend>雪花装饰</legend><div class="decorations">
              ${config.decorations.map((name, index) => `<button type="button" class="choice decoration" data-key="decoration" data-value="${index}">${name}</button>`).join('')}
            </div></fieldset>
          </div>
        </div>
        <div class="submit-dock"><p data-error role="status" class="error" hidden></p><button class="button primary" type="submit">落进邮园</button></div>
      </form>
    </section>`;
  const form = view.querySelector('form');
  const preview = view.querySelector('[data-preview]');
  const error = view.querySelector('[data-error]');
  const submit = form.querySelector('[type=submit]');
  const choices = [...form.querySelectorAll('[data-key]')];
  const randomize = form.querySelector('[data-random]');
  const picker = form.querySelector('[data-custom-color]');

  function refresh() {
    preview.innerHTML = SnowflakeRenderer.svg(draft.params, 250);
    const { custom_rgb } = draft.params;
    const [, hex] = snowflakeColor(draft.params);
    const custom = custom_rgb != null;
    if (picker.value !== hex.toLowerCase()) picker.value = hex;
    picker.closest('label').classList.toggle('selected', custom);
    choices.forEach(button => button.setAttribute('aria-pressed',
      (button.dataset.key !== 'color' || !custom) &&
      draft.params[button.dataset.key] === Number(button.dataset.value)));
  }

  function update(params) {
    if (Object.keys(params).every(key => params[key] === draft.params[key])) return;
    draft = { params, token: null };
    save(draftKey, draft);
    error.hidden = true;
    refresh();
  }
  function busy() {
    submit.textContent = pending ? '正在落进邮园…' : '落进邮园';
    [submit, randomize, picker, ...choices].forEach(control => { control.disabled = pending; });
  }

  choices.forEach(button => button.addEventListener('click', () => {
    const key = button.dataset.key;
    const params = { ...draft.params, [key]: Number(button.dataset.value) };
    if (key === 'color') params.custom_rgb = null;
    update(params);
  }));
  function customize() {
    if (/^#[\da-f]{6}$/i.test(picker.value)) {
      update({ ...draft.params, color: 0, custom_rgb: Number.parseInt(picker.value.slice(1), 16) });
    }
  }
  picker.addEventListener('input', customize);
  picker.addEventListener('change', customize);
  randomize.addEventListener('click', () => update(randomFlake()));
  const sync = () => {
    if (!pending) {
      const saved = load(draftKey);
      if (saved) draft = saved;
      if (load('animate-id')) {
        go('/success');
        return;
      }
    }
    busy();
  };
  window.addEventListener('snow-submit-settled', sync);

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (pending) return;
    draft.token ||= submissionId();
    save(draftKey, draft);
    error.hidden = true;
    pending = true;
    busy();
    try {
      const result = await api.submit({ ...draft.params, submission_id: draft.token });
      save('mine', result.id);
      save('receipt', result);
      save(draftKey, null);
      if (active || location.hash === '#/create') {
        save('animate-id', result.id);
        go('/success');
      }
    } catch (failure) {
      if (failure.status === 409) {
        draft.token = null;
        save(draftKey, draft);
      }
      if (active || location.hash === '#/create') {
        const notice = document.querySelector('.creator [data-error]');
        if (notice) {
          notice.textContent = failure.message + ' 可保留当前雪花并重试。';
          notice.hidden = false;
        }
      }
    } finally {
      pending = false;
      window.dispatchEvent(new Event('snow-submit-settled'));
    }
  });
  refresh();
  busy();
  return () => {
    active = false;
    window.removeEventListener('snow-submit-settled', sync);
  };
}

