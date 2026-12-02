import { strict as assert } from 'node:assert';
import { spawn } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const dist = fileURLToPath(new URL('./dist/', import.meta.url));

// Use the shipping Python bridge, with a local HTTP transport in place of the Pyodide CDN.
const server = spawn('python', ['-X', 'utf8', '-B', '-u', '-c', `
import os, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from io import BytesIO
from openpyxl import Workbook
os.chdir(sys.argv[1])
sys.path.insert(0, os.path.join(os.getcwd(), 'python'))
from bridge import dispatch
class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path != '/fixture.xlsx':
            return super().do_GET()
        workbook = Workbook()
        workbook.active.title = 'A'
        workbook.active.append([4, 1])
        workbook.active.append([1, 3])
        right = workbook.create_sheet('B')
        right.append([6])
        right.append([7])
        data = BytesIO()
        workbook.save(data)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data.getvalue())
    def do_POST(self):
        try:
            body = dispatch(self.rfile.read(int(self.headers['Content-Length'])).decode()).encode()
            self.send_response(200)
        except Exception as exc:
            body = str(exc).encode()
            self.send_response(400)
        self.end_headers()
        self.wfile.write(body)
server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
print(server.server_port, flush=True)
server.serve_forever()
`, dist], {stdio: ['ignore', 'pipe', 'inherit']});

let browser;
try {
  const port = await new Promise((resolve, reject) => {
    server.stdout.once('data', data => resolve(Number(String(data).trim())));
    server.once('exit', code => reject(new Error(`Test server exited (${code})`)));
  });
  const url = `http://127.0.0.1:${port}`;
  browser = await chromium.launch({
    executablePath: process.env.MATRIXLAB_TEST_CHROME,
    args: ['--no-sandbox']
  });
  const page = await browser.newPage({acceptDownloads: true});
  page.on('pageerror', error => console.error(error.message));
  await page.addInitScript(() => { window.showSaveFilePicker = undefined; });
  await page.route('**/worker.js?*', route => route.fulfill({
    contentType: 'application/javascript',
    body: `
postMessage({type:'ready',version:'test'});
onmessage=async ({data:{id,action,payload}})=>{
  const response=await fetch('/test-bridge',{method:'POST',body:JSON.stringify({action,payload})});
  postMessage(response.ok ? {id,type:'result',result:await response.json()} :
    {id,type:'error',error:await response.text()});
};`
  }));
  await page.route('**/image-import.js*', route => route.fulfill({
    contentType: 'application/javascript',
    body: 'export async function readMatrixImage() { return "4 1\\n1 3"; }'
  }));
  await page.route('**/api/account-config', route => route.fulfill({status: 404}));
  await page.goto(url);
  await page.waitForSelector('#open-project:enabled');
  await page.selectOption('#operation', {label: 'Giải hệ AX = B'});

  const locator = selector => page.locator(selector);
  const confirm = async () => {
    await locator('#action-confirm').click();
    await page.waitForSelector('#action-dialog', {state:'hidden'});
  };
  const upload = async (button, file) => {
    const chooser = page.waitForEvent('filechooser');
    await locator(button).click();
    await (await chooser).setFiles(file);
  };
  const value = async (operand, row, col, expected) => {
    await page.waitForFunction(({operand,row,col,expected}) =>
      Number(document.querySelector(`[aria-label="${operand} hàng ${row} cột ${col}"]`)?.value) === expected,
    {operand,row,col,expected});
  };
  const excelFile = {name:'mau.xlsx', mimeType:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    buffer:Buffer.from(await (await fetch(`${url}/fixture.xlsx`)).arrayBuffer())};
  const plain = (name, text) => ({name, mimeType:'text/plain', buffer:Buffer.from(text)});
  await upload('#import-matrix', plain('A.txt','8 1\n1 3'));
  await value('A',1,1,8);
  await upload('#b-import-matrix', plain('B.txt','9\n7'));
  await value('B',1,1,9);
  await upload('#import-matrix', excelFile);
  await value('A',1,1,4);
  await upload('#b-import-matrix', excelFile);
  await value('B',1,1,6);
  await upload('#open-project', plain('A.txt','8 1\n1 3'));
  await confirm();
  await value('A',1,1,8);
  await upload('#open-project', excelFile);
  await confirm();
  await value('A',1,1,4);
  await value('B',1,1,6);
  await upload('#b-import-matrix', plain('broken.xlsx','broken'));
  await page.getByText('Tệp Excel cần được lưu ở định dạng .xlsx.', {exact:true}).waitFor();
  await value('B',1,1,6);
  for (const button of ['#import-matrix','#b-import-matrix','#open-project']) {
    await upload(button, {name:'sample.png', mimeType:'image/png', buffer:Buffer.from([0x89,0x50,0x4e,0x47])});
    await page.waitForSelector('#image-review[open]');
    await locator('#image-review-cancel').click();
  }

  const save = async (extension) => {
    const dialog = locator('dialog[aria-labelledby="save-file-title"]');
    await dialog.locator('input').fill('matrixlab-test');
    const pending = page.waitForEvent('download');
    await dialog.getByRole('button',{name:'Lưu',exact:true}).click();
    const download = await pending;
    assert.equal(download.suggestedFilename(), `matrixlab-test.${extension}`);
    return readFile(await download.path());
  };
  for (const format of ['xlsx','txt','csv','mtx','npz']) {
    await page.selectOption('#export-format',format);
    await locator('#export-input').click();
    const data = await save(format);
    assert(data.length > 0);
    if (format === 'xlsx') {
      const records = await page.evaluate(async bytes => {
        const {readWorkbookMatrices} = await import('/workbook-import.js?v=matrix-files');
        return readWorkbookMatrices(new File([new Uint8Array(bytes)],'A.xlsx'));
      }, [...data]);
      assert.equal(records[0].source,'4 1\n1 3');
    }
    if (format === 'txt') assert.deepEqual(String(data).trim().split(/\s+/).map(Number),[4,1,1,3]);
    await upload('#open-project',{name:`round-trip.${format}`, mimeType:'application/octet-stream', buffer:data});
    await confirm();
  }
  await upload('#open-project',excelFile);
  await confirm();
  for (const format of ['xlsx','txt','csv','mtx','npz']) {
    await page.selectOption('#b-export-format',format);
    await locator('#b-export-input').click();
    const data = await save(format);
    assert(data.length > 0);
    await upload('#b-import-matrix',{name:`B.${format}`, mimeType:'application/octet-stream', buffer:data});
    if (format === 'xlsx' || format === 'txt' || format === 'csv') await value('B',1,1,6);
  }
  await upload('#open-project',excelFile);
  await confirm();
  await locator('#calculate').click();
  await page.waitForSelector('#download-result:enabled');
  await page.setViewportSize({width:390,height:844});
  await locator('#jump-to-results').click();
  assert.equal(await page.evaluate(() => document.activeElement.id), 'result-title');
  await locator('#jump-to-input').click();
  assert.equal(await page.evaluate(() => document.activeElement.id), 'operation');
  await page.setViewportSize({width:1280,height:800});
  for (const [format,ext] of [['xlsx','xlsx'],['txt','txt'],['csv','csv'],['mtx','mtx'],['npz','npz'],['html','html'],['latex','tex']]) {
    await locator('#download-result').click();
    await page.selectOption('#result-download-format',format);
    await locator('#result-download-form button[value=download]').click();
    const data = await save(ext);
    assert(data.length > 0);
    if (format === 'txt') assert.deepEqual(String(data).trim().split(/\s+/).map(Number),[1,2]);
  }
  await locator('#export-report').click();
  await save('html');
  await page.evaluate(() => {
    window.showSaveFilePicker = async ({suggestedName}) => ({
      createWritable: async () => ({
        write: async blob => { window.testSavedFile = [suggestedName, await blob.text()]; },
        close: async () => {}
      })
    });
  });
  await locator('#export-report').click();
  const picker = locator('dialog[aria-labelledby="save-file-title"]');
  await picker.locator('input').fill('bao-cao');
  await picker.getByRole('button',{name:'Lưu',exact:true}).click();
  await page.waitForFunction(() => window.testSavedFile?.[0] === 'bao-cao.html' &&
    window.testSavedFile[1].includes('<!doctype html>'));
  await picker.waitFor({state:'hidden'});
  await page.goto(`${url}/lab/index.html`);
  await page.getByRole('tab', {name:'Hệ phương trình'}).click();
  const downloads = locator('.lab-download summary');
  await page.waitForFunction(() => document.getElementById('csv')?.onclick);
  for (const [control,ext] of [['csv','csv'],['png','png'],['json','json'],['session','matrixlab'],['bundle','zip']]) {
    await downloads.click();
    await locator('#'+control).click();
    try { await save(ext); }
    catch (error) { throw new Error(`Lab export ${control} failed`, {cause:error}); }
  }
  await locator('#bench').click();
  await downloads.click();
  await locator('#benchCsv').click();
  await save('csv');
  console.log('Passed file pickers A/B/project, OCR review with fixture, format round-trips, result export and Lab downloads.');
} finally {
  try { await browser?.close(); } finally { server.kill(); }
}
