---
// Bilingual text helper: renders EN or ZH depending on the build's base path.
const baseUrl = import.meta.env.BASE_URL;
const isZh = baseUrl.endsWith('/zh/');
export const lang = isZh ? 'zh' : 'en';
export const t = (en: string, zh: string) => (isZh ? zh : en);
---
