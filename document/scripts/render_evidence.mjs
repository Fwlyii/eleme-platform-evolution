import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.REPORT_PLAYWRIGHT || 'playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../report-assets');
const definitions = JSON.parse(fs.readFileSync(path.join(root, 'evidence-cards.json'), 'utf8'));
const escape = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
const browser = await chromium.launch({ executablePath: process.env.REPORT_CHROME || '/opt/google/chrome/chrome', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1120, height: 900 }, deviceScaleFactor: 2 });
  for (const definition of definitions) {
    await page.setContent(`<html lang="zh-CN"><meta charset="utf-8"><style>
      body{margin:0;padding:24px;background:white;font-family:"Noto Sans CJK SC",sans-serif;color:#1e293b}
      main{width:1020px;padding:22px;border:1px solid #cbd5e1;border-radius:14px;background:#f8fafc}
      h1{font-size:23px;color:#075985;margin:0 0 12px}p{font-size:14px;color:#475569}
      pre{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65;background:#0f172a;color:#e2e8f0;padding:20px;border-radius:10px;font-size:13px}
      footer{font-size:12px;color:#64748b}
      </style><main><h1>${escape(definition.title)}</h1><p>${escape(definition.note)}</p><pre>${escape(definition.text)}</pre><footer>${escape(definition.provenance)}</footer></main></html>`);
    await page.evaluate(() => document.fonts.ready);
    await page.locator('main').screenshot({ path: path.join(root, 'diagrams', definition.filename) });
  }
} finally {
  await browser.close();
}
