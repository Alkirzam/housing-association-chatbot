
# HousingChatbot

**HousingChatbot** is a comprehensive chatbot application designed for housing association management. It allows tenants to interact with a chatbot for reporting issues, paying rent, asking questions, and viewing reports. The project includes API endpoints, a stateful chatbot, database integration, utility functions, and performance tests.

---

## Table of Contents

- [Features](#features)
- [Folder Structure](#folder-structure)
- [Prerequisites](#prerequisites)
- [Installation & Setup](#installation--setup)
- [Running the Application](#running-the-application)
- [Testing](#testing)
  - [Test Files Overview](#test-files-overview)
  - [Running All Tests](#running-all-tests)
  - [Running Locust Performance Tests](#running-locust-performance-tests)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- **Chat Interface:** Engage with a tenant-focused chatbot.
- **Issue Reporting:** Report issues (e.g., plumbing problems) with optional photo uploads.
- **Tenant Registration:** New tenant registration with input validation.
- **Language Support:** Multilingual support (English, Arabic, French).
- **Performance Testing:** Performance testing powered by Locust.
- **Database Integration:** SQLite database for managing tenant and issue records.
- **Utility Functions:** Common helper functions to streamline operations.

---

## Folder Structure

```
HousingChatbot/
├── app/
│   ├── __init__.py
│   ├── admin_routes.py
│   ├── bi_routes.py
│   ├── chatbot.py
│   ├── config.py
│   ├── database.py
│   ├── routes.py
│   ├── utils.py
│   ├── static/
│   │   ├── css/style.css
│   │   ├── js/admin.js
│   │   ├── js/app.js
│   │   ├── js/bi-dashboard.js
│   │   └── chatbot-favicon.ico
│   └── templates/
│       ├── admin_base.html
│       ├── admin_knowledge_base.html
│       ├── admin.html
│       ├── index.html
│       └── login.html
├── test/
│   ├── __init__.py
│   ├── locustfile.py
│   ├── simulate_chat.py
│   ├── test_api.py
│   ├── test_chatbot.py
│   ├── test_chatbot_unit.py
│   ├── test_database.py
│   ├── test_database_unit.py
│   ├── test_integration.py
│   ├── test_performance_locust.py
│   └── test_utils_unit.py
├── uploads/
├── .env
├── housing_association.db
├── knowledge_base.txt
├── requirements.txt
├── pytest.ini
└── run.py
```

---
## Admin login
user name: admin
password: adminpass

## Prerequisites

- **Python** 3.10 (recommended)
- **Virtual Environment:** Recommended for isolating dependencies
- **Dependencies:** Listed in `requirements.txt`

---

## Installation & Setup

1. **Clone or Download the Project:**
   Place the files in a local directory.

2. **Create and Activate Virtual Environment:**

   ```bash
   python -m venv .venv
   ```

   - On **PowerShell**:
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - On **Command Prompt**:
     ```cmd
     .\.venv\Scripts\activate.bat
     ```

3. **Install Dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Download spaCy Language Model:**

   ```bash
   python -m spacy download en_core_web_md
   ```

5. **Initialize the Database:**

   Open Python shell:

   ```bash
   python
   ```

   Then run:

   ```python
   from app.database import init_db
   init_db()
   ```

---

## Running the Application

Start the Flask application:

```bash
flask run
```

The API will be available at `http://localhost:5000`.

---

## Testing

This project includes unit, integration, and performance tests.

### Test Files Overview

| Test File                   | Purpose |
|----------------------------|---------|
| `test_api.py`              | Tests `/api/chat` endpoint responses |
| `test_chatbot_unit.py`     | Verifies chatbot flows (language, reports, etc.) |
| `test_chatbot.py`          | Tests core chatbot functionality |
| `test_database_unit.py`    | Tests DB functions like registration/reporting |
| `test_database.py`         | Additional DB interaction tests |
| `test_integration.py`      | Integration tests (e.g., chatbot + DB) |
| `test_utils_unit.py`       | Tests utility functions |
| `test_performance_locust.py` | Load test using Locust |
| `simulate_chat.py`         | Manual test simulation script |
| `locustfile.py`            | Custom Locust configuration |

---

### Running All Tests

```bash
pytest
```

---

### Running Locust Performance Tests

```bash
locust -f test/test_performance_locust.py --host http://localhost:5000
```

Access Locust UI at [http://localhost:8089](http://localhost:8089).

---

## Troubleshooting

- **ModuleNotFoundError:**
  - Ensure `__init__.py` exists in folders like `app/`, `test/`.
  - Add project root to `sys.path` in test files if needed.

- **Locust Host Error:**
  - Provide the `--host` argument or define it in your Locust user class.

- **Test Discovery Issues:**
  - Ensure test files follow the `test_*.py` naming convention.

---

## Contributing

Pull requests and contributions are welcome. For suggestions or issues, contact the maintainer directly.

---

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for more details.


