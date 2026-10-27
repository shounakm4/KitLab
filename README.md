# KitLab

B2B2C event equipment rental marketplace (IS2108 project).

Stack: Django 5.2, Python 3.13, SQLite, plain HTML/CSS.
Team: Shounak, Danial, Poorvek.

## Local setup

The outer `kitlab/` folder contains `requirements.txt` and `readme.txt`. The ignored `venv/` is at the repository root. The Django project is in `kitlab/kitlabproj/`, with its settings package at `kitlab/kitlabproj/kitlabproj/`.

See [kitlab/readme.txt](kitlab/readme.txt) for setup and run commands. The catalogue, calendar and quotes now read database records. Run `load_demo_data` after migrations for fictional demo records. Customer booking confirmation and payments are not implemented yet.

The [shared catalogue and availability contract](docs/day3-day4-contract.md) records the new models, migrations, service interface and remaining booking work.
