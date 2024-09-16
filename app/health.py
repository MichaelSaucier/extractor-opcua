import requests
import sys

result = requests.get('http://localhost/up')
if result.status_code == 200:
    sys.exit(0)
else:
    sys.exit(1)