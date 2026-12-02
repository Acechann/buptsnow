const memory = new Map();
const unsaved = new Set();

export function load(key) {
  try {
    if (unsaved.has(key)) return memory.get(key);
    return JSON.parse(localStorage.getItem(`snow-bupt:${key}`));
  } catch {
    return memory.get(key) ?? null;
  }
}

export function save(key, value) {
  memory.set(key, value);
  try {
    if (value === null) localStorage.removeItem(`snow-bupt:${key}`);
    else localStorage.setItem(`snow-bupt:${key}`, JSON.stringify(value));
    unsaved.delete(key);
  } catch {
    // In private or restricted browsers, keep the session usable in memory.
    unsaved.add(key);
  }
}

export const number = id => `No.${String(id).padStart(4, '0')}`;
export function beijing(timestamp, full = false) {
  const remaining = full ? { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' } : {};
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit', ...remaining,
  }).format(new Date(timestamp));
}

