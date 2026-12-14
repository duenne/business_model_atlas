import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

export async function atlasBrowser() {
    const {chromium} = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE).href);
    const browser = await chromium.launch({
        executablePath:process.env.CHROMIUM_EXECUTABLE || undefined,
        args:process.env.ATLAS_CHROMIUM_SINGLE_PROCESS === '1' ? ['--single-process','--disable-gpu','--disable-crash-reporter'] : [],
    });
    const url = 'https://atlas.test/business_model_atlas/';
    const dist = resolve('dist');
    const mime = {html:'text/html', js:'text/javascript', css:'text/css', json:'application/json'};
    const page = await browser.newPage({viewport:{width:1366,height:900}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route(`${url}**`, async route => {
        const resource = new URL(route.request().url()).pathname.slice(new URL(url).pathname.length) || 'index.html';
        const file = resolve(dist, resource);
        assert.ok(file.startsWith(dist + sep));
        try {
            await route.fulfill({body:await readFile(file), contentType:mime[file.split('.').at(-1)]});
        } catch (error) {
            if (error.code !== 'ENOENT') throw error;
            await route.fulfill({status:404});
        }
    });
    return {browser,url,page,errors};
}
