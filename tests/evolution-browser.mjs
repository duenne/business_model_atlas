import assert from 'node:assert/strict';
import {atlasBrowser} from './browser-harness.mjs';

const {browser,url,page,errors} = await atlasBrowser();
const family = id => page.locator('#family-choice').selectOption(id);
const familyTab = id => page.locator(`[data-family-tab="${id}"]`).click();
const selectModel = id => page.locator('#model').selectOption(id);
const chooseYear = (slider,y,event) => page.locator(slider).evaluate((input,[value,type])=>{
    input.value=String(value);
    input.dispatchEvent(new Event(type,{bubbles:true}));
},[y,event]);
const view=page.locator('#evolutionView');

try {
    await page.goto(url);
    await page.locator('.model-head h2').filter({hasText:'Volkswagen'}).waitFor();
    assert.equal(await page.locator('.canvas-grid .block').count(),9);
    assert.equal(await view.isVisible(),false);
    await page.locator('#modeEvolution').click();
    await view.getByRole('heading',{name:'Automobilherstellung',exact:true}).waitFor();
    assert.equal(await view.locator('.evolution-timeline > li').count(),6);
    await page.locator('#family-filter').selectOption('historical');
    assert.equal(await view.locator('.evolution-timeline > li').count(),4);
    await page.locator('#family-filter').selectOption('active');
    await view.getByText('Für diesen Filter sind keine passenden Phasen belegt.').waitFor();
    await chooseYear('#family-year',1955,'change');
    assert.equal(await page.locator('#year').inputValue(),'1955');
    assert.equal(await view.locator('.evolution-timeline > li').count(),1);
    await view.locator('[data-evolution-model="vw-kaefer-1950-1960"]').click();
    await page.locator('.model-head h2').filter({hasText:'Volkswagen Typ 1'}).waitFor();
    await page.locator('[data-tab="unit"]').click();
    await page.getByText('Historischer Listenpreis 1954',{exact:true}).waitFor();
    assert.match(await page.locator('#extra-0').textContent(),/3\.950 DEM/);
    await page.locator('[data-tab="evolution"]').click();
    await page.getByRole('button',{name:'Entwicklungslinie und Vergleich ↗'}).click();
    await page.locator('#family-filter').selectOption('declining');
    await chooseYear('#family-year',1926,'change');
    assert.equal(await view.locator('.evolution-timeline > li').count(),1);
    await view.getByRole('heading',{name:/Standardisierte Massenproduktion/}).waitFor();

    await family('landwirtschaft');
    assert.equal(await view.locator('.evolution-timeline > li').count(),5);
    await familyTab('compare');
    await page.locator('#compare-canvas-left').selectOption('agrar-kapital-2010');
    await page.locator('#compare-canvas-right').selectOption('agrar-praezision-2020');
    await view.getByText(/Differenz.*36\.358 Betriebe/).waitFor();
    await family('lebensmitteleinzelhandel');
    await page.locator('#compare-canvas-left').selectOption('handel-supermarkt-1960');
    await page.locator('#compare-canvas-right').selectOption('handel-discount-1980');
    assert.ok(await view.locator('.canvas-comparison-row.different').count());
    assert.equal(await view.locator('.canvas-comparison-row').count(),9);
    await view.getByText(/keine Kennzahlen mit gleicher Einheit/).waitFor();

    await chooseYear('#year',2019,'input');
    await familyTab('map');
    const marker=view.locator('.orientation-dot');
    await marker.waitFor();
    assert.equal(await marker.count(),1);
    await marker.click();
    await view.getByText(/46,241 % Exportquote · 26,169 %/).waitFor();
    await page.locator('#orientation-level').selectOption('model');
    assert.equal(await marker.count(),0);
    await view.getByText('Qualitative Einordnungen',{exact:true}).waitFor();
    await page.locator('#orientation-level').selectOption('industry');
    await view.getByRole('button',{name:'Economic Impact Profile öffnen ↗'}).click();
    await page.locator('#impactView').getByRole('heading',{name:'Deutsche Automobilindustrie',exact:true}).waitFor();
    await page.locator('[data-impact-tab="orientation"]').click();
    await page.locator('#impactView').getByText('Importpenetration',{exact:true}).waitFor();
    assert.equal(await page.locator('#impactView summary').filter({hasText:'Importpenetration'}).innerText(),'Importpenetration\nUnbekannt');

    await page.locator('#modeModels').click();
    await selectModel('vw-2010-2020');
    await page.locator('[data-tab="orientation"]').click();
    assert.match(await page.locator('#tabContent summary').filter({hasText:'Auslandsproduktionsquote'}).innerText(),/80,5 %/);
    assert.match(await page.locator('#tabContent summary').filter({hasText:'Exportquote'}).innerText(),/Unbekannt/);

    await page.setViewportSize({width:390,height:844});
    await page.locator('#modeEvolution').click();
    await family('fotografie');
    await familyTab('timeline');
    assert.equal(await view.locator('.evolution-timeline > li').count(),4);
    await family('lebensmitteleinzelhandel');
    await page.locator('#family-filter').selectOption('substituted');
    await view.getByRole('heading',{name:'Nachbarschaftsladen um 1930',exact:true}).waitFor();
    await familyTab('compare');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth),true);
    if(process.env.ATLAS_MOBILE_SCREENSHOT){
        await view.scrollIntoViewIfNeeded();
        await page.screenshot({path:process.env.ATLAS_MOBILE_SCREENSHOT});
    }
    assert.deepEqual(errors,[]);
    console.log('PASS: version 6 family lines, Canvas changes, orientation, EIP links and responsive layout');
} finally {
    await browser.close();
}
