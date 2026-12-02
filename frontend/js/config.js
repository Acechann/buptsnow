export const config = {
  title: '雪落邮园',
  subtitle: '一人一片雪，共赴一场冬',
  intro: '这个冬天，邀请你为邮园添一片雪。每一片独一无二的雪花，都将成为这场冬日降雪的一部分。',
  api: '/api',
  shapes: ['初雪', '冰晶', '星芒', '绒雪', '银霜', '冬梦', '花霰', '冰羽', '雪冠', '晶窗'],
  colors: [
    ['纯雪白', '#F5F9FF'], ['冰川蓝', '#A8D8FF'], ['星夜蓝', '#739FC5'],
    ['梦幻紫', '#D5C5FF'], ['暖冬金', '#E8CE9C'], ['晨曦粉', '#F6C9D8'], ['薄荷青', '#B7E8DF'],
  ],
  decorations: ['无装饰', '星光', '光环', '冰晶粒子', '流光', '冰棱', '雪珠', '冬青', '月牙'],
  maxFlakes: 32,
  galleryInterval: 15000,
  allowRecreate: true,
  enablePostcard: false,
};

export function snowflakeColor({ color, custom_rgb }) {
  if (!Number.isInteger(custom_rgb) || custom_rgb < 0 || custom_rgb > 0xffffff) {
    return config.colors[color];
  }
  const hex = '#' + custom_rgb.toString(16).padStart(6, '0').toUpperCase();
  return [`自定义色 ${hex}`, hex];
}

