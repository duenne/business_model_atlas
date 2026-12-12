import copy
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from evolution_data import calculate, compile_evolution, validate_transitions
from evolution_research import validate_proposal
from impact_data import ROOT, compile_impact, read


class EvolutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        models=read('data/index.json')['models']
        cls.impact=compile_impact(models)
        cls.atlas=compile_evolution(models,cls.impact)

    def test_four_families_three_complete_lines_and_original_ids(self):
        families=self.atlas['families']
        self.assertEqual({key:len(family['members']) for key,family in families.items()},
                         {'automobilherstellung':6,'landwirtschaft':5,'lebensmitteleinzelhandel':5,'fotografie':4})
        members=self.atlas['members']
        for original in ['ford-1920-1927','vw-2010-2020','kleinbauer-1900','kodak-1888-1910']:
            self.assertIn(original,members)
        self.assertEqual(members['ford-1920-1927']['lifecycle'][-1]['status'],'discontinued')
        self.assertEqual(len(members['vw-kaefer-1950-1960']['canvas']),9)
        self.assertTrue(all(x['evidence_ids'] for item in members.values() for x in item['lifecycle']))

    def test_scope_and_formulas(self):
        scope=dict(year=2019,geography='DE',basis='C29',product='mixed',price_basis='current',unit='EUR',status='documented')
        def metric(name,n,**kw):
            return dict(scope,measure=name,value=n,**kw)
        export=metric('exports',30)
        output=metric('output',100)
        self.assertEqual(calculate('export-quota',[export,output]),30)
        self.assertEqual(calculate('export-quota',[{**export,'value':0},output]),0)
        self.assertIsNone(calculate('export-quota',[export,{**output,'value':0}]))
        self.assertIsNone(calculate('export-quota',[{**export,'value':None},output]))
        self.assertIsNone(calculate('export-quota',[{**export,'status':'hypothetical'},output]))
        self.assertIsNone(calculate('export-quota',[{**export,'measure':'foreign_turnover'},output]))
        self.assertIsNone(calculate('export-quota',[{**export,'geography':'Global'},output]))
        self.assertIsNone(calculate('export-quota',[{**export,'price_basis':'real'},output]))
        inputs=metric('intermediate_imports',15)
        self.assertAlmostEqual(calculate('imported-intermediate-share',[inputs,output,metric('gross_value_added',40)]),25)
        self.assertIsNone(calculate('imported-intermediate-share',[inputs,output,metric('gross_value_added',100)]))
        goods=dict(product='final_products')
        product_data=[{**metric(k,v),**goods} for k,v in [('product_imports',40),('product_output',100),('product_exports',20)]]
        self.assertAlmostEqual(calculate('import-penetration',product_data),100/3)
        self.assertEqual(calculate('net-exports',[product_data[2],product_data[0]]),-20)
        self.assertEqual(calculate('domestic-value-share',[metric('domestic_export_value',12),export]),40)
        workers={**metric('workers',25),'unit':'Personen'}
        places={**metric('establishments',5),'unit':'Betriebsstätten'}
        self.assertEqual(calculate('workers-per-establishment',[workers,places]),5)
        self.assertEqual(calculate('foreign-production-share',[metric('foreign_production',80),metric('world_production',100)]),80)
        self.assertEqual(calculate('foreign-owned-output-share',[metric('foreign_owned_output',20),output]),20)

    def test_selected_observations_and_absent_metrics(self):
        rows=self.atlas['orientation']['industry/de-auto-2010']['annual'][2019]
        self.assertAlmostEqual(rows['export-quota']['value'],46.241165,places=5)
        self.assertAlmostEqual(rows['imported-intermediate-share']['value'],26.169482,places=5)
        self.assertAlmostEqual(rows['domestic-value-share']['value'],73.540637,places=5)
        self.assertNotIn('import-penetration',rows)
        self.assertEqual(rows['net-exports']['product'],'final_products')
        self.assertNotIn('export-quota',self.atlas['orientation']['model/vw-2010-2020']['annual'][2019])
        self.assertEqual(self.atlas['orientation']['model/vw-2010-2020']['annual'][2019]['foreign-production-share']['value'],80.5)

    def test_bad_relationships_are_rejected(self):
        members=copy.deepcopy(self.atlas['members'])
        same=[k for k,m in members.items() if m['family_id']=='automobilherstellung'][:2]
        edge=dict(source=same[0],target=same[1],relation='predecessor',geography='Test',note='Test',
                  drivers=['technology'],status='unknown',evidence_ids=[],**{'from':1900,'to':1900})
        group={'automobilherstellung':{'id':'automobilherstellung','links':[edge]}}
        self.assertEqual(len(validate_transitions(group,members,self.atlas['evidence'])),1)
        reverse={**edge,'source':same[1],'target':same[0]}
        group['automobilherstellung']['links'].append(reverse)
        with self.assertRaisesRegex(ValueError,'time direction'):
            validate_transitions(group,members,self.atlas['evidence'])
        members[same[1]]['from']=members[same[0]]['from']
        with self.assertRaisesRegex(ValueError,'cyclic'):
            validate_transitions(group,members,self.atlas['evidence'])
        group['automobilherstellung']['links']=[{**edge,'target':'handel-discount-1980'}]
        with self.assertRaisesRegex(ValueError,'crosses families'):
            validate_transitions(group,members,self.atlas['evidence'])

    def test_json_schemas(self):
        for directory,name in [('families','family'),('transitions','transitions'),('orientation','orientation'),
                               ('evidence/evolution','evolution-evidence')]:
            schema=read(f'data/schemas/{name}.schema.json')
            Draft202012Validator.check_schema(schema)
            validator=Draft202012Validator(schema)
            for path in (ROOT/'data'/directory).glob('*.json'):
                with self.subTest(path=path.name):
                    validator.validate(read(path))

    def test_research_requires_scoped_cited_source(self):
        task=dict(id='test-geo',track='orientation',family_id='automobilherstellung')
        url='https://example.org/stats'
        result=dict(sources=[dict(id='source',title='Table',publisher='Example',url=url)],
                    evidence=[dict(id='e1',source_id='source',year=2019,geography='Deutschland',locator='row 2019',
                        definition='share',unit='%',claim='share',value=10,status='documented')],
                    missing_versions=[],transitions=[],orientation=[
                        dict(target_type='industry',target_id='de-auto-2010',metric='export-quota',year=2019,
                             geography='Deutschland',definition='exports / output',evidence_ids=['e1'])],gaps=[])
        industry={x['id']:x for x in self.impact['industries']}
        self.assertEqual(validate_proposal(result,{url},task,self.atlas,industry),result)
        with self.assertRaisesRegex(ValueError,'outside documented web'):
            validate_proposal(result,set(),task,self.atlas,industry)
        result['evidence'][0]['geography']='Global'
        with self.assertRaisesRegex(ValueError,'geography mismatch'):
            validate_proposal(result,{url},task,self.atlas,industry)


if __name__=='__main__':
    unittest.main()
