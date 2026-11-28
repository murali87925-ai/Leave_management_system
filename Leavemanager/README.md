# Leave Manager (Django)

Employees apply for leave, the manager approves or rejects, and the rules are applied automatically.

## Run in VS Code (Windows)
1. Unzip, then in VS Code: File > Open Folder > select the `LeaveManager` folder.
2. Open the terminal: Terminal > New Terminal.
3. Create and activate a virtual environment:
       python -m venv venv
       venv\Scripts\activate          (Mac/Linux: source venv/bin/activate)
   If PowerShell blocks it, run once:  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
4. Install Django:
       pip install -r requirements.txt
5. Set up the database (a ready database is included, this is safe to run anyway):
       python manage.py migrate
       python manage.py seed_users
6. Start the server:
       python manage.py runserver
7. Open http://127.0.0.1:8000/ in your browser.

## Two separate logins
- Employee login: http://127.0.0.1:8000/login/
- Manager login:  http://127.0.0.1:8000/login/manager/
An employee cannot log in on the manager page, and a manager cannot log in on the employee page.
(You can also switch with the two tabs at the top of the login card.)

## Demo logins
| Role     | Username | Password   |
|----------|----------|------------|
| Manager  | manager  | manager123 |
| Employee | rahul    | rahul123   |
| Employee | priya    | priya123   |
| Employee | arjun    | arjun123   |

## Extras
- Run the automated rule checks:  python manage.py test
- Unlock a blocked account early: python manage.py createsuperuser, open /admin/,
  Profiles > select user > action "Unlock selected accounts". Blocks also expire after 5 minutes.

## Where each rule lives
| Rule                                        | File                |
|---------------------------------------------|---------------------|
| 3 failed attempts block, session, logout    | leaves/views.py     |
| Only logged-in users, role checks           | leaves/views.py     |
| From/to date and overlap validation         | leaves/forms.py     |
| Sundays not counted                         | leaves/utils.py     |
| Approval, balance check and reduction       | leaves/views.py (decide_leave) |
| 12-day starting balance                     | leaves/models.py, config/settings.py |
| Templates (separate from Python logic)      | templates/          |

## Troubleshooting
- "python is not recognized": install Python from python.org and tick "Add Python to PATH", then reopen VS Code.
- Port already in use: python manage.py runserver 8001  (then open http://127.0.0.1:8001/)
- Stop the server: press Ctrl + C in the terminal.
- Page looks plain (no styling): make sure you started the server from inside the LeaveManager folder.
