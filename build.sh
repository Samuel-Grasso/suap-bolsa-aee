#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt

python suap/manage.py collectstatic --no-input
python suap/manage.py migrate
python suap/manage.py popular_dados
