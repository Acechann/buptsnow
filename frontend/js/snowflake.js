import { snowflakeColor } from './config.js';

function mulberry32(seed) {
  return () => {
    seed = (seed + 0x6D2B79F5) | 0;
    let value = Math.imul(seed ^ (seed >>> 15), seed | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

const presets = [
  { nodes: [26, 45, 64], widths: [17, 19, 14], length: 84, stroke: 2.65, tips: true },
  { nodes: [28, 57], widths: [20, 23], length: 84, stroke: 2.1, crystal: true },
  { nodes: [51, 70], widths: [11, 9], length: 88, stroke: 1.7, tips: true },
  { nodes: [22, 36, 51, 66, 77], widths: [11, 15, 17, 15, 9], length: 87, stroke: 2.2, twigs: true },
  { nodes: [31, 57], widths: [13, 14], length: 79, stroke: 3, tips: true, frost: true },
  { nodes: [21, 40, 58, 73], widths: [11, 19, 21, 12], length: 89, stroke: 2, twigs: true, crystal: true, tips: true },
  { nodes: [18, 64], widths: [12, 9], length: 88, stroke: 1.9,
    motif: 'M0-28C-17-40-19-62 0-81C19-62 17-40 0-28Z M0-34C-9-47-10-59 0-70C10-59 9-47 0-34Z' },
  { nodes: [18, 29, 41, 53, 65, 75], widths: [11, 17, 22, 21, 15, 8], length: 88, stroke: 1.55, curved: true },
  { nodes: [22, 44], widths: [12, 19], length: 88, stroke: 2.1,
    motif: 'M-21-63l1-14 12 7L0-89l8 19 12-7 1 14Q0-52-21-63Z M-11-62Q0-57 11-62' },
  { nodes: [17, 68], widths: [8, 9], length: 86, stroke: 1.8,
    motif: 'M0-21l15-25-15-25-15 25Z M0-31l9-15-9-15-9 15Z M0-73l6-7-6-7-6 7Z' },
];
const turns = [0, 60, 120, 180, 240, 300];
const round = value => Number(value.toFixed(2));

function branch(preset, seed) {
  const random = mulberry32(seed);
  let path = `M0 0V-${preset.length}`;
  preset.nodes.forEach((node, index) => {
    const y = round(node + random() * 3 - 1.5);
    const width = round(preset.widths[index] * (0.87 + random() * 0.26));
    const end = round(y + width * 0.9);
    for (const side of [-1, 1]) {
      if (preset.curved) {
        const bend = round(width * 0.78) * side;
        const rise = round(y + width * 0.15);
        path += `M0 -${y}Q${bend} -${rise} ${side * width} -${end}`;
      } else {
        path += `M0 -${y}L${side * width} -${end}`;
      }
      if (!preset.frost && (preset.twigs || index === 1)) {
        const x = round(width * 0.58) * side;
        const middle = round(y + width * 0.52);
        path += `M${x} -${middle}v-${round(width * 0.48)}`;
        if (preset.twigs) path += `M${x} -${middle}l${side * round(width * 0.48)} -2`;
      }
    }
    if (preset.crystal) path += `M0 -${y}l${width} -${round(width * 0.9)}L0 -${round(end + 7)}L-${width} -${end}Z`;
    if (preset.frost) path += `M-5 -${round(y + 7)}L0 -${round(y + 12)}l5 5`;
  });
  if (preset.tips) {
    const y = preset.length - 5;
    path += `M0 -${y - 5}l-4 -5 4 -6 4 6Z`;
  }
  if (preset.motif) path += preset.motif;
  return turns.map(angle => `<path d="${path}" transform="rotate(${angle})"/>`).join('');
}

function ornament(type) {
  if (type === 2) return '<circle r="97" fill="none" stroke-width="1" opacity=".5"/><circle r="102" fill="none" stroke-width=".6" opacity=".28"/>';
  const shapes = [
    '', '<path d="M0-103l1.5 4.5L6-97l-4.5 1.5L0-91l-1.5-4.5L-6-97l4.5-1.5Z"/>',
    '', '<path d="M0-103l3 5-3 5-3-5Z"/><circle cx="9" cy="-92" r="1.6"/>',
    '<path d="M-13-96Q4-102 16-93" fill="none" stroke-width="1.5"/><circle cx="15" cy="-94" r="2"/>',
    '<path d="M0-107l5 9-5 8-5-8Z M0-107v17 M-5-98H5" fill="none" stroke-width="1.2"/>',
    '<circle cy="-100" r="3.5" fill="none" stroke-width="1.3"/><circle cx="-11" cy="-96" r="1.3"/><circle cx="11" cy="-96" r="1.3"/>',
    '<path d="M0-89v-12m0 8Q-8-92-9-100q7 0 9 7m0-2q8 1 9-7-7 0-9 7" fill="none" stroke-width="1.25"/><circle cy="-104" r="1.8"/>',
    '<path d="M4-103a7 7 0 1 0 4 11 7 7 0 0 1-4-11Z"/><circle cx="8" cy="-100" r="1.45"/>',
  ];
  return shapes[type] ? turns.map(angle => `<g transform="rotate(${angle + 30})">${shapes[type]}</g>`).join('') : '';
}

export const SnowflakeRenderer = {
  svg({shape, color, custom_rgb, decoration, rotation, seed, renderer_version = 1}, size = 220) {
    if (renderer_version !== 1) throw new RangeError('Unsupported snowflake renderer version');
    const preset = presets[shape];
    const [, ink] = snowflakeColor({ color, custom_rgb });
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="-110 -110 220 220" aria-hidden="true" focusable="false">
      <g transform="rotate(${rotation})" stroke="${ink}" stroke-linecap="round" stroke-linejoin="round">
        <g fill="none" stroke-width="${preset.stroke}">${branch(preset, seed)}<path d="M0-12 10.39-6v12L0 12-10.39 6V-6Z"/></g>
        <g fill="${ink}" stroke-width=".8" opacity=".72">${ornament(decoration)}</g>
      </g></svg>`;
  },
};

export const heroFlake = { shape: 5, color: 1, decoration: 1, rotation: 0, seed: 734209, renderer_version: 1 };

