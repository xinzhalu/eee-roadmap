#!/bin/bash
cd /home/pine/websites/eee-roadmap
exec python3 -u build-zh-meta.py >> /tmp/eee-zhmeta.log 2>&1
