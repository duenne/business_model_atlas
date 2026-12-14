import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_database import build_database
from foundation import Foundation, ROOT, current, raw, read
from import_price_indices import stage
from import_statistics import refresh
from normalize_values import available, compare, compute, normalize, reference_data


class FoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = Foundation().validate()
        cls.refs, cls.factors = reference_data(cls.atlas)

    def test_roundtrip_every_v6_document(self):
        manifest = raw('data/reference/v6-baseline.json')
        self.assertEqual(len(manifest['documents']), 123)
        for path, digest in manifest['documents'].items():
            with self.subTest(path=path):
                data = json.dumps(read(path), sort_keys=True, ensure_ascii=False, separators=(',', ':'))
                self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), digest)

    def test_schemas_and_status_preservation(self):
        for name, paths in [('observation', sorted((ROOT/'data/observations').glob('*.json'))),
                            ('reference-series', [ROOT/'data/reference/series/values.json'])]:
            schema = raw(f'data/schemas/{name}.schema.json')
            Draft202012Validator.check_schema(schema)
            validate = Draft202012Validator(schema, format_checker=FormatChecker()).validate
            for path in paths:
                with self.subTest(path=path.name):
                    validate(raw(path))
        observed = current(self.atlas.observations['obs:vw-2010-2020:e3'])
        self.assertEqual((observed['legacy_status'],observed['review_status']), ('legacy_unreviewed','pending'))
        self.assertFalse(any(rev['status'] == 'unknown' and rev['value_decimal'] is not None
                             for rev in self.atlas.revisions.values()))
        self.assertEqual(self.atlas.aliases['observation:v6-unit-inputs']['kleinbauer-1900/price'],
                         self.atlas.aliases['observation:v6-model-views']['kleinbauer-1900/revenues/0'])
        beetle = self.atlas.aliases['observation:v6-evolution']['beetle-list-price-1954']
        self.assertEqual(len(current(self.atlas.observations[beetle])['evidence_ids']), 2)

    def test_reference_years_and_area(self):
        rye = self.atlas.observations['obs:kleinbauer-1900:e3']
        rev = current(rye)
        result, = available(self.atlas, rye, rev, self.refs)
        self.assertEqual(Decimal(result['value_decimal']), Decimal('1167.81'))
        self.assertEqual(result['reference_ids'], ['ref:bb-reich-mark:1901:1'])
        self.assertEqual(result['target_year'], 2025)
        self.assertIn('Berliner', result['uncertainty'])
        self.assertEqual(current(rye)['value_decimal'], '140.7')
        historical = self.refs['ref-series:bb-reich-mark:1']
        self.assertIsNone(normalize(self.atlas, rye, rev, 'historical_purchasing_power', historical, target_year=2024)['value_decimal'])
        wrong_area = {**rye, 'geography_id':'geo:de-west'}
        self.assertIn('Referenzgebiet', normalize(self.atlas, wrong_area, rev, 'historical_purchasing_power', historical)['reason'])
        wrong_period = {**rye, 'period_id':'period:1927'}
        self.assertIn('Währungsregime', normalize(self.atlas, wrong_period, rev, 'historical_purchasing_power', historical)['reason'])
        german_wages = self.atlas.observations['obs:de-auto-2010-gross-wages:2019']
        cpi, = available(self.atlas, german_wages, current(german_wages), self.refs)
        self.assertEqual(cpi['reference_ids'], ['ref:de-vpi-2020:2019:1', 'ref:de-vpi-2020:2025:1'])
        self.assertAlmostEqual(float(cpi['value_decimal']), 59881 * 121.9 / 99.5)
        real = self.atlas.observations['obs:de-auto-2010-real-gva:2019']
        result, = available(self.atlas, real, current(real), self.refs)
        self.assertEqual(result['target_year'], 2020)
        self.assertEqual(result['value_decimal'], current(real)['value_decimal'])
        self.assertFalse(result['reference_ids'])
        self.assertIn('weitere Deflation', normalize(self.atlas, real, current(real), 'cpi_deflation')['reason'])
        yield_row = self.atlas.observations['obs:kleinbauer-1900:e2']
        self.assertEqual(available(self.atlas,yield_row,current(yield_row),self.refs), [])

    def test_exact_scale_negative_and_directions(self):
        self.assertEqual(Decimal(compute('cpi_deflation','100',['80','120'],'index')), 150)
        self.assertEqual(Decimal(compute('cpi_deflation','-100',['80','120'],'index')), -150)
        self.assertEqual(Decimal(compute('market_fx','100',['0.9'],'target_per_source')), 90)
        self.assertEqual(Decimal(compute('legal_conversion','195.583',['1.95583'],'source_per_target')), 100)
        self.assertEqual(Decimal(compute('labor_time_equivalent','240',['12'],'source_per_target')), 20)
        self.assertEqual(Decimal(compute('ppp','150',['1.5'],'source_per_target')), 100)
        self.assertEqual(Decimal(compute('sector_deflation','100',['80','120'],'index')), 150)
        with self.assertRaises(ValueError):
            compute('ppp','100',['0'],'source_per_target')
        with self.assertRaises(ValueError):
            compute('historical_purchasing_power','100',['2'],'index')
        self.assertEqual(compute('market_fx','123456789012345678901234.567891',['1.01'],'target_per_source'),
                         '124691356902469135690246.91356991')

    def test_missing_and_historical_comparison(self):
        rye = self.atlas.observations['obs:kleinbauer-1900:e3']
        missing_factor = {**self.refs['ref-series:bb-reich-mark:1'], 'values':[]}
        result = normalize(self.atlas, rye, current(rye), 'historical_purchasing_power', missing_factor)
        self.assertIsNone(result['value_decimal'])
        self.assertIn('fehlt', result['reason'])
        a = self.atlas.observations['obs:vw-kaefer-1950-1960:beetle-list-price-1954']
        b = self.atlas.observations['obs:evolution:beetle-list-price-1957']
        self.assertEqual(compare(self.atlas,a,b)[0], 'qualified')
        a = self.atlas.observations['obs:reich-agrar-1900-rye-harvest:1900']
        b = self.atlas.observations['obs:de-agrar-2010-rye-harvest:2010']
        self.assertEqual(compare(self.atlas,a,b)[0], 'not_comparable')

    def test_failed_relations_and_scientific_revision(self):
        atlas = copy.deepcopy(self.atlas)
        original = atlas.observations['obs:kleinbauer-1900:e3']
        first = current(original)
        date = '2026-12-12T14:00:00+00:00'
        revision = {**first, 'id': original['id'] + ':r2', 'revision_no':2, 'value_decimal':'141.00',
                    'recorded_at':date, 'review_status':'verified'}
        first['superseded_at'] = date
        original['revisions'].append(revision)
        atlas.revisions[revision['id']] = revision
        atlas.validate()
        old, = available(atlas,original,first,self.refs)
        new, = available(atlas,original,revision,self.refs)
        self.assertNotEqual(old['id'],new['id'])
        self.assertEqual(old['reference_ids'],new['reference_ids'])
        self.assertEqual(Decimal(old['value_decimal']), Decimal('1167.81'))
        first['input_revision_ids'].append(revision['id'])
        revision['input_revision_ids'] = [first['id']]
        with self.assertRaisesRegex(ValueError,'Cyclic derivation'):
            atlas.validate()
        revision['input_revision_ids'] = ['obs:nonexistent:r1']
        with self.assertRaisesRegex(ValueError,'unknown derivation input'):
            atlas.validate()

    def test_reference_revision_keeps_prior_factors_reproducible(self):
        row = self.atlas.observations['obs:kleinbauer-1900:e3']
        revision = current(row)
        old_ref = self.refs['ref-series:bb-reich-mark:1']
        newer = copy.deepcopy(old_ref)
        newer['id'] = 'ref-series:bb-reich-mark:2'
        newer['values'][-1].update(id='ref:bb-reich-mark:1901:2',value_decimal='8.4')
        old = normalize(self.atlas,row,revision,'historical_purchasing_power',old_ref)
        revised = normalize(self.atlas,row,revision,'historical_purchasing_power',newer)
        self.assertNotEqual(old['id'],revised['id'])
        self.assertEqual(old['value_decimal'],'1167.81')
        self.assertEqual(revised['value_decimal'],'1181.88')

    def test_staged_csv_values_and_read_only_research(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'reference.csv'
            path.write_text('year,value_decimal,locator\n1901,8.30,p. 1\n',encoding='utf-8')
            target, proposal = stage('ref-series:bb-reich-mark:1',path,'Fixture','2026-12-12')
            self.assertFalse(target.exists())
            self.assertEqual(proposal['values'][0]['value_decimal'],'8.30')
            self.assertEqual(proposal['values'][0]['quality'],'pending')
            path.write_text('year,value,flag\n2019,59882.123456789012345,\n',encoding='utf-8')
            pending = refresh('de-auto-2010','de-auto-2010-gross-wages',path,dry_run=True)
            self.assertEqual(pending['de-auto-2010-gross-wages']['observations']['2019']['value'],
                             Decimal('59882.123456789012345'))
            raw_cell = current(self.atlas.observations['obs:de-auto-2010-gross-wages:2019'])
            self.assertEqual(Decimal(raw_cell['value_decimal']),Decimal('59881'))

    def test_database_views_integrity_and_atomic_rebuild(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'atlas.sqlite'
            build_database(path, self.atlas)
            image = path.read_bytes()
            build_database(path, self.atlas)
            self.assertEqual(path.read_bytes(),image)
            with sqlite3.connect(path) as db:
                db.execute('PRAGMA foreign_keys=ON')
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
                self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("INSERT INTO family_members VALUES ('missing','missing','draft')")
                examples = (ROOT/'database/examples.sql').read_text().split(';')
                for i, query in enumerate(examples):
                    if query.strip():
                        with self.subTest(example=i+1):
                            self.assertTrue(db.execute(query).fetchall())
                end, coverage = db.execute("SELECT employment_average_approx, annual_count FROM v_industry_decade_employment_approximate WHERE subject_id='sub:industry:de-auto-2010' AND decade=2010").fetchone()
                self.assertEqual(coverage, 10)
                self.assertGreater(end, 800000)
                self.assertEqual(db.execute("SELECT count(*) FROM bmc_blocks").fetchone(), (22*9,))
                self.assertEqual(db.execute("SELECT count(*) FROM transitions").fetchone(), (17,))
                self.assertEqual(db.execute("SELECT count(*) FROM derivation_inputs WHERE output_revision_id='obs:evolution:amne-c29-2019-output:r1'").fetchone(), (2,))
                self.assertGreater(db.execute('SELECT count(*) FROM v_unit_economics_gaps').fetchone()[0], 0)
            with patch('build_database.normalization_tables',side_effect=ValueError('bad source release')):
                with self.assertRaises(ValueError):
                    build_database(path,self.atlas)
            self.assertEqual(path.read_bytes(),image)


if __name__ == '__main__':
    unittest.main()
