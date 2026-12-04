#!/bin/bash
cd /home/pine/websites/eee-roadmap
exec python3 -u build-zh-ui.py >> /tmp/eee-zhui.log 2>&1
