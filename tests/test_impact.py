import copy
import io
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from economic_research import validate_discovery
from impact_calculator import annual_records, decade_summary, derive, divide
from impact_data import ROOT, compile_impact, indexed, read, validate_series
from import_statistics import decode_csv, decode_eurostat, guard_existing_observations


class CalculationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = compile_impact(read('data/index.json')['models'])

    def test_all_annual_ratios(self):
        values = {
            'gva': 200, 'national_gva': 1000, 'real_gva': 100, 'employment': 1000, 'work_hours': 2000000,
            'employee_compensation': 100, 'wage_tax': 5, 'corporate_tax': 3, 'trade_tax': 4, 'other_tax': 2,
            'capital_stock': 300, 'rd': 20, 'io_direct_employment': 1000, 'indirect_employment': 500,
            'domestic_export_gva': 60, 'exports': 80,
            **dict.fromkeys(self.bundle['fiscal_scenario']['contributions'], 1),
        }
        records = {key: dict(id=f'{key}:2019', value=value, basis='same', geography='DE', concept='gva',
                            price_basis='current', effect_basis='disjoint-io', status='documented')
                   for key, value in values.items()}
        answers = {
            'gva_per_worker':200000, 'gva_per_hour':100, 'employment_per_real_gva':10, 'wage_share':50,
            'fiscal_intensity':7, 'social_intensity':4, 'capital_intensity':300000, 'rd_intensity':10,
            'employment_multiplier':1.5, 'domestic_value_share':75, 'national_gva_share':20,
        }
        for metric, answer in answers.items():
            with self.subTest(metric=metric):
                spec = self.bundle['metrics'][metric]['derived']
                result = derive(metric, spec, records)
                self.assertAlmostEqual(result['value'], answer)
                self.assertEqual(result['evidence_ids'], [records[key]['id'] for key in spec['inputs']])
                denominator = spec['inputs'][0 if metric == 'employment_multiplier' else -1]
                for invalid in [0, -1, None]:
                    missing = {**records, denominator: {**records[denominator], 'value': invalid}}
                    if invalid is None:
                        del missing[denominator]
                    self.assertIsNone(derive(metric, spec, missing)['value'])

    def test_comparability_and_precision(self):
        self.assertIsNone(divide(True, 5))
        self.assertIsNone(divide(10, float('inf')))
        profile = next(p for p in self.bundle['industries'] if p['id'] == 'de-auto-2010')
        results = profile['derived']['2019']
        self.assertAlmostEqual(results['gva_per_worker']['value'], 132630e6 / 916000)
        self.assertAlmostEqual(results['national_gva_share']['value'], 132630 / 3182023 * 100)
        self.assertIsNone(results['gva_per_hour']['value'])
        self.assertIsNone(results['rd_intensity']['value'])
        self.assertIsNone(results['employment_multiplier']['value'])
        self.assertGreater(results['domestic_value_share']['value'], 0)
        self.assertLessEqual(results['domestic_value_share']['value'], 100)
        ikt = next(p for p in self.bundle['industries'] if p['id'] == 'de-ikt-2010')
        self.assertEqual(ikt['derived']['2020']['gva_per_worker']['status'], 'estimated')
        self.assertIsNone(ikt['derived']['2019']['national_gva_share']['value'])

    def test_effects_share_a_model(self):
        spec = self.bundle['metrics']['employment_multiplier']['derived']
        direct = dict(id='direct:2019', value=10, basis='de', status='documented', effect_basis='shock-1')
        indirect = dict(id='indirect:2019', value=5, basis='de', status='documented', effect_basis='shock-2')
        result = derive('employment_multiplier', spec, {'io_direct_employment':direct,'indirect_employment':indirect})
        self.assertIsNone(result['value'])

    def test_decade_partial_and_stocks(self):
        series = dict(metric='employment', unit='Personen', kind='annual_average', observations={
            '2009':{'value':80,'status':'documented'}, '2010':{'value':100,'status':'documented'},
            '2011':{'value':None,'status':'unknown'}, '2012':{'value':120,'status':'estimated'},
            '2013':{'value':10000,'status':'hypothetical'},
        })
        result = decade_summary(series, 2010)
        self.assertEqual(result, {'years':[2010,2012], 'annual_count':2, 'average':110,
                                  'employment_years':220.0, 'includes_estimates':True})
        self.assertNotIn('average', decade_summary({**series, 'kind':'point'}, 2010))
        self.assertNotIn('end_stock', decade_summary({**series, 'kind':'year_end_stock'}, 2010))
        series['observations']['2019'] = {'value':91,'status':'documented'}
        self.assertEqual(decade_summary({**series, 'kind':'year_end_stock'}, 2010)['end_stock'], 91)
        self.assertEqual(decade_summary({**series, 'kind':'annual_flow'}, 2010)['total'], 311)
        auto = self.bundle['series']['de-auto-2010-employment']
        self.assertEqual(decade_summary(auto, 2020)['years'], [2020])


class StatisticsTests(unittest.TestCase):
    def test_json_stat_sparse_flags_and_scale(self):
        payload = {'class':'dataset','id':['geo','time','unit'],'size':[1,3,2],
                   'dimension':{
                       'geo':{'category':{'index':['DE']}},
                       'time':{'category':{'index':{'2020':2,'2018':0,'2019':1}}},
                       'unit':{'category':{'index':['OTHER','THS_PER']}},
                   },
                   'value':{'1':10.2,'3':0},'status':{'1':'e p','5':'c'}}
        rows = decode_eurostat(payload, {'geo':'DE','unit':'THS_PER'}, 2018, 2020, 1000)
        self.assertEqual(rows['2018']['value'], 10200)
        self.assertEqual(rows['2018']['status'], 'estimated')
        self.assertEqual(rows['2019']['value'], 0)
        self.assertEqual(rows['2020'], {'value':None,'status':'unknown','flag':'c'})
        with self.assertRaises(ValueError):
            decode_eurostat(payload, {'geo':'FR','unit':'THS_PER'}, 2018, 2020)

    def test_csv_and_protect_published_values(self):
        rows = decode_csv(io.StringIO('year,value,flag\n2018,3.8,e\n2019,:,c\n2020,0,\n'), 2018, 2020)
        example = {'id':'example','observations':{'2019':{'value':4,'status':'documented'}}}
        with self.assertRaises(ValueError):
            guard_existing_observations(example, rows)
        with self.assertRaises(ValueError):
            decode_csv(io.StringIO('year,value\n2018,1\n2018,2\n'), 2018, 2020)

    def test_all_profiles_and_evidence_match_schemas(self):
        for directory in ['industries','economies','timeseries']:
            name = {'industries':'industry','economies':'economy','timeseries':'timeseries'}[directory]
            schema = read(f'data/schemas/{name}.schema.json')
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(schema)
            for path in (ROOT / 'data' / directory).glob('*.json'):
                with self.subTest(path=path.name):
                    validator.validate(read(path))

    def test_evidence_has_scope_and_unknown_is_null(self):
        bundle = compile_impact(read('data/index.json')['models'])
        rows = [bundle['series']['de-auto-2010-gva']]
        record = annual_records(rows, 2019)['gva']
        self.assertEqual(record['id'], 'de-auto-2010-gva:2019')
        self.assertEqual(record['geography'], 'Deutschland')
        self.assertIn('nama_10_a64', record['locator'])
        series = copy.deepcopy(rows[0])
        series['observations']['2019'] = {'value':0,'status':'unknown'}
        profile = next(p for p in bundle['industries'] if p['id'] == series['profile_id'])
        with self.assertRaisesRegex(ValueError, 'unknown must be null'):
            validate_series(series, profile, bundle['metrics'], bundle['sources'])

    def test_research_rejects_unsourced_or_out_of_scope_proposal(self):
        models = indexed(read('data/index.json')['models'], 'models')
        bundle = compile_impact(list(models.values()))
        profile = next(p for p in bundle['industries'] if p['id']=='de-auto-2010')
        url = 'https://example.org/table'
        draft = {'sources':[{'id':'table','title':'Example','publisher':'Example','url':url}],
                 'facts':[{'source_id':'table','metric':'employment','unit':'Personen','geography':'Deutschland',
                           'year':2019,'value':10,'status':'documented','definition':'yearly','locator':'row 2019'}],
                 'gaps':[],'estimates':[],'model_links':[],'profile_notes':[]}
        self.assertEqual(validate_discovery(draft,{url},profile,bundle['metrics'],models), draft)
        with self.assertRaises(ValueError):
            validate_discovery(draft,set(),profile,bundle['metrics'],models)
        draft['facts'][0]['geography']='US'
        with self.assertRaises(ValueError):
            validate_discovery(draft,{url},profile,bundle['metrics'],models)


if __name__ == '__main__':
    unittest.main()
