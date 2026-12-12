import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const {chromium} = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE).href);
const browser = await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE || undefined});
const url = 'https://atlas.test/business_model_atlas/';
const dist = resolve('dist');
const contentTypes = {html:'text/html', js:'text/javascript', css:'text/css', json:'application/json'};
const page = await browser.newPage({viewport:{width:1366,height:900}});
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.route(`${url}**`, async route => {
    const resource = route.request().url().slice(url.length) || 'index.html';
    const file = resolve(dist, resource);
    assert.ok(file.startsWith(dist + sep));
    try {
        await route.fulfill({body:await readFile(file), contentType:contentTypes[file.split('.').at(-1)]});
    } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        await route.fulfill({status:404});
    }
});
const button = name => page.getByRole('button', {name, exact:true});
const heading = name => page.getByRole('heading', {name, exact:true}).waitFor();
const compare = kind => page.locator(`[data-compare="${kind}"]`);
const chooseYear = value => page.locator('#year').evaluate((input, year) => {
    input.value = year;
    input.dispatchEvent(new Event('input', {bubbles:true}));
}, String(value));

try {
    await page.goto(url);
    await page.locator('.model-head h2').filter({hasText:'Volkswagen'}).waitFor();
    assert.equal(await page.locator('.block').count(), 9);
    await button('Unit Economics').click();
    await page.locator('#unit-contribution').waitFor();
    await button('Dekaden entdecken').click();
    await button('Deutschland ↗').click();
    await heading('Deutschland');
    await button('Deutsche Automobilindustrie ↗').click();
    await heading('Deutsche Automobilindustrie');
    assert.equal(await page.locator('.impact-card').count(), 4);
    await button('Volkswagen · 2010–2020 ↗').click();
    await button('Canvas').click();
    await page.locator('.block').first().waitFor();
    await page.getByText('Branchenprofil im Wirtschaftskontext',{exact:true}).click();
    await button('Deutsche Automobilindustrie ↗').click();
    await button('Staatsfinanzen und Sozialversicherung').click();
    await page.getByText('Fiskalisches Szenario berechnen',{exact:true}).click();
    await page.getByLabel('Bruttoentgeltsumme (Mio. EUR)',{exact:true}).fill('100');
    await page.getByLabel('Effektive Lohnsteuerquote (%)').fill('12');
    assert.match(await page.locator('[data-fiscal-output="wage_tax"]').textContent(), /12 Mio\. EUR/);
    assert.equal(await page.locator('[data-fiscal-output="total"]').textContent(), '—');

    await button('Vergleich').click();
    assert.equal(await compare('metric').inputValue(), 'employment');
    await compare('right').selectOption('de-agrar-2010');
    await page.locator('.impact-chart').waitFor();
    await compare('type').selectOption('decades');
    await compare('left').selectOption('de-agrar-2010');
    await compare('right').selectOption('reich-agrar-1900:1900');
    await page.getByText(/Eingeschränkte Vergleichbarkeit/).waitFor();
    await page.getByText(/Stichtag 1907/).waitFor();
    await compare('metric').selectOption('rye_harvest');
    await page.getByText(/EU-Standardfeuchtigkeit/).waitFor();

    await page.setViewportSize({width:390,height:844});
    const noOverflow = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
    assert.equal(await noOverflow(), true);
    await chooseYear(1907);
    await button('Branchen').click();
    await heading('Landwirtschaft im Deutschen Kaiserreich');
    await button('Quellen').click();
    await page.getByText('Roggenernte',{exact:true}).click();
    await page.getByText(/Gesamter amtlich veröffentlichter Roggenernteertrag/).waitFor();
    assert.equal(await noOverflow(), true);
    assert.deepEqual(errors, []);
    console.log('PASS: Chromium desktop and mobile, subpath build, navigation, evidence, comparisons and scenario');
} finally {
    await browser.close();
}
