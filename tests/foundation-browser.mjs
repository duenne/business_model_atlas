import assert from 'node:assert/strict';
import {atlasBrowser} from './browser-harness.mjs';

const {browser,page,url,errors} = await atlasBrowser();
const button = name => page.getByRole('button', {name,exact:true});
const chooseYear = value => page.locator('#year').evaluate((input, year) => {
    input.value = year;
    input.dispatchEvent(new Event('input',{bubbles:true}));
},String(value));

try {
    const requests = [];
    page.on('request', request => requests.push(request.url()));
    await page.goto(url);
    await page.getByText(/Version 7\.0\.0/).waitFor();
    await chooseYear(1900);
    await page.locator('#model').selectOption('kleinbauer-1900');
    await page.getByRole('heading', {name:/Kleinbäuerlicher Familienbetrieb/}).waitFor();
    await button('Kennzahlen').click();
    const rye = page.locator('.metrics .metric').filter({hasText:'Roggen-Großhandelspreis'}).first();
    await rye.getByText('Originalwert und Vergleichswert',{exact:true}).click();
    const method = rye.getByLabel('Bewertungsmethode');
    assert.equal(await method.inputValue(),'original');
    assert.match(await rye.locator('[data-valuation-result="original"]').textContent(), /140,7 Mark\/t/);
    await method.selectOption('0');
    const result = rye.locator('[data-valuation-result="0"]');
    assert.match(await result.textContent(), /EUR\/t/);
    assert.match(await result.textContent(), /Preisstand 2025/);
    assert.match(await result.textContent(), /Zeile 1901/);
    await method.selectOption('original');
    assert.equal(await result.isVisible(),false);
    assert.equal(await rye.locator('[data-valuation-result="original"]').isVisible(),true);

    await chooseYear(2019);
    await button('Branchen & Volkswirtschaft').click();
    await page.getByRole('heading',{name:'Deutsche Automobilindustrie',exact:true}).waitFor();
    await button('Beschäftigung').click();
    const wages = page.locator('.impact-row').filter({
        has:page.getByText('Bruttolöhne und -gehälter',{exact:true}),
    });
    await wages.locator('summary').first().click();
    await wages.getByText('Originalwert und Vergleichswert',{exact:true}).click();
    await wages.getByLabel('Bewertungsmethode').selectOption('0');
    assert.match(await wages.locator('[data-valuation-result="0"]').textContent(), /61111-0001/);
    await button('Wertschöpfung').click();
    const volume=page.locator('.impact-row').filter({has:page.getByText('Bruttowertschöpfung, preisbereinigt',{exact:true})});
    await volume.locator('summary').first().click();
    await volume.getByText('Originalwert und Vergleichswert',{exact:true}).click();
    assert.match(await volume.locator('[data-valuation-result="original"]').textContent(), /Referenzjahr 2020/);
    assert.equal(await volume.getByRole('combobox').count(),0);
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth),true);
    const versioned = requests.filter(url => /\.(?:js|css|json)\?v=/.test(url));
    assert.ok(versioned.length > 10);
    assert.equal(new Set(versioned.map(url=>new URL(url).search)).size,1);
    assert.deepEqual(errors,[]);
    console.log('PASS: valuation in Chromium, preserved original, source dates, CPI, official volume and versioned subpath');
} finally {
    await browser.close();
}
