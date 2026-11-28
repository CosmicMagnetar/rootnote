"""Small executable external checkout app. Replace with your own real test runner."""
import json, os
flags=json.loads(os.environ['ROOTNOTE_FLAGS_JSON'])
failed=flags['checkout_v2'] and flags['payment_route']=='beta' and not flags['fraud_guard']
print(json.dumps({'ok':not failed,'code':'CHECKOUT-502' if failed else 'CHECKOUT-200', 'message':'External application test (no real payments)'}))
