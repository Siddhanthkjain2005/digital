#!/bin/sh
cd -P -- "$(dirname -- "$0")/../code/assistant" || exit 1
exec /usr/bin/env python3 serve.py --open
