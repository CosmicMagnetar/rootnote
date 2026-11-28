"""CI-friendly JUnit report for a bounded executable-test investigation."""
from xml.etree.ElementTree import Element, SubElement, tostring

def junit_xml(report):
    trials=report.get('trials',[])
    suite=Element('testsuite', name='rootnote-flag-investigation', tests=str(len(trials)), failures='0', errors='0')
    failures=0
    for idx, trial in enumerate(trials):
        case=SubElement(suite,'testcase',name='combination_%03d'%idx,classname='rootnote.flag_matrix')
        if not trial['stable']:
            SubElement(case,'error',message='Flaky or invalid test result').text='Test execution inconclusive'
            failures+=1
        else:
            SubElement(case,'system-out').text=f"Observed: {trial['result']}; changed flags: {', '.join(trial['changes'])}"
    suite.set('errors',str(failures))
    if report.get('status')!='verified_in_test_space':
        case=SubElement(suite,'testcase',name='investigation_verdict',classname='rootnote')
        SubElement(case,'failure',message='No verified reproduction').text=report.get('status','inconclusive')
        suite.set('failures','1')
        suite.set('tests',str(len(trials)+1))
    return tostring(suite,encoding='unicode',xml_declaration=True)
