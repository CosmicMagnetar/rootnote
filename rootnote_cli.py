"""Rootnote offline CLI: verify an executable application test without server."""
import argparse,json,sys
from pathlib import Path
from adapter import analyze_scenario,generate_regression,AdapterError
from reports import junit_xml

def main():
    p=argparse.ArgumentParser(description='Rootnote executable-test flag minimizer')
    p.add_argument('scenario',help='JSON scenario with an executable test and flag states')
    p.add_argument('--output',default='artifacts/investigation.json')
    p.add_argument('--generate-test',default=None)
    p.add_argument('--junit',default=None,help='Write CI-readable JUnit XML evidence')
    p.add_argument('--flagsmith-identities', nargs=2, metavar=('HEALTHY', 'FAILING'),
                   help='Capture both snapshots from the configured Flagsmith SDK API')
    a=p.parse_args()
    try:
        report=analyze_scenario(a.scenario, identities=a.flagsmith_identities)
        target=Path(a.output);target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(report,indent=2))
        if a.generate_test:
            test_path=Path(a.generate_test)
            test_path.parent.mkdir(parents=True,exist_ok=True)
            test_path.write_text(generate_regression(a.scenario,report,test_path=test_path))
        if a.junit:
            Path(a.junit).parent.mkdir(parents=True,exist_ok=True)
            Path(a.junit).write_text(junit_xml(report))
        print(json.dumps({'status':report['status'],'minimal_failure_signatures':report['minimal_failure_signatures'],
                          'minimum_repairs':len(report['minimum_repairs']),'configuration_count':report['configuration_count'],
                          'receipt':str(target),'sha256':report['receipt_sha256']}))
        return 0 if report['status']=='verified_in_test_space' else 2
    except (AdapterError,ValueError,OSError) as e:
        print(json.dumps({'status':'error','error':str(e)}),file=sys.stderr)
        return 3

if __name__=='__main__':sys.exit(main())
