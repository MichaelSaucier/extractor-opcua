#!/bin/bash
#
# Copyright (C) 2024 Transpara LLC. All rights reserved.
#

docker build -t transpara/extractor-opcua:kube-test .

docker push transpara/extractor-opcua:kube-test
