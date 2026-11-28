# Campus Library Desk Management System

A beginner-friendly Flask + SQLite project based on the Alliance University "Campus Library Desk" problem statement.

## Features
- Student and librarian login with separate dashboards.
- Invalid-login message and account block after 3 incorrect password attempts.
- Librarian can add books to the catalogue.
- Students can view Book ID, title, author, and available copies.
- Students can borrow at most 3 active books and cannot borrow the same book twice at the same time.
- Each loan has a 7-day due date.
- Late fine is ₹2 per overdue day, capped at ₹50 per book.
- Student dashboard shows active loans and overdue status.
- Librarian dashboard shows all active loans with student name and due date.

## Requirements
- Python 3.10 or newer
- Visual Studio Code
- VS Code Python extension

## Run in VS Code (Windows)

1. Extract `campus_library_desk.zip`.
2. Open the extracted `campus_library_desk` folder in VS Code.
3. Open Terminal -> New Terminal.
4. Create a virtual environment:

   ```powershell
   python -m venv .venv
   ```

5. Activate it:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, run this once in the terminal:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

6. Install Flask:

   ```powershell
   pip install -r requirements.txt
   ```

7. Start the application:

   ```powershell
   python app.py
   ```

8. Open this address in your browser:

   http://127.0.0.1:5000

## Demo accounts

| Role | Username | Password |
|---|---|---|
| Student | `student1` | `student123` |
| Librarian | `librarian` | `admin123` |

## Database
The `library.db` SQLite database is created automatically the first time the app runs. It is safe to delete `library.db` if you want to reset the sample data; it will be recreated on the next run.

## Notes
- The account lock is intentionally demonstrated in this local coursework app. The librarian dashboard currently includes the account-reset endpoint, but no separate user-management screen.
- This is a local development project. Before real deployment, change `SECRET_KEY`, turn off Flask debug mode, add CSRF protection, and use stronger account-management controls.
