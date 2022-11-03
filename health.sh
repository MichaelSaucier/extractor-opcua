# Copyright (C) 2022 Transpara LLC. All rights reserved.
#
# Check health status of container running telegraf and targeting tstore
#


curl --fail $promURL -H 'accept: application/json' -d '' || exit 1
# curl --fail http://localhost:8080 || exit 1
