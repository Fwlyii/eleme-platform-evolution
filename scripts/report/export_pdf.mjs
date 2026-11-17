import { createRequire } from 'node:module';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.REPORT_PLAYWRIGHT || 'playwright');
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../../docs');
const browser = await chromium.launch({ executablePath: process.env.REPORT_CHROME || '/opt/google/chrome/chrome', headless: true });
try {
  const page = await browser.newPage();
  await page.goto('file://' + path.join(root, 'report-assets/report_master.html'));
  await page.evaluate(() => document.fonts.ready);
  const missing = await page.locator('img').evaluateAll(images => images.filter(image => !image.complete || image.naturalWidth === 0).map(image => image.src));
  if (missing.length) throw new Error('Missing report figures: ' + missing.join(', '));
  await page.pdf({
    path: path.join(root, '软件工程中级实践-饿了吧平台演进实验报告.pdf'),
    format: 'A4', printBackground: true, displayHeaderFooter: true,
    headerTemplate: '<div style="width:100%;font-size:8px;color:#64748b;text-align:right;padding-right:16mm;font-family:Noto Sans CJK SC,sans-serif;">《软件工程中级实践》实验报告 · 饿了吧平台演进实践</div>',
    footerTemplate: '<div style="width:100%;font-size:8px;color:#64748b;text-align:center;">第 <span class="pageNumber"></span> 页 / 共 <span class="totalPages"></span> 页</div>',
    margin: { top: '20mm', right: '16mm', bottom: '20mm', left: '16mm' }
  });
} finally {
  await browser.close();
}
