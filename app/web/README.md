# app/web

Server-rendered UI and JSON API for the local flow: accounts, create/fund a
bounty, private submission, 5+5 run, code verdict, clearly labelled mock payout
receipt, executed patch retest, audit log, plus the public no-login `/judge`
one-action demo (`judge.py`) and the cookieless JSON judge API (`judge_api.py`)
used by `frontend/`. Never holds a payout key in a browser.
