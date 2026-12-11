# GasLink AI in-app Notifications (Django 6 / PostgreSQL)

This package adds a NEW Django app. It does NOT replace accounts, orders,
reports, recommendations, or your existing chatbot files.

## 1. Back up and extract

```bash
cd ~/lpg_fyp/lpg_system
source ../venv/bin/activate
mkdir -p ~/gaslink_backup_before_notifications
cp lpg_system/settings.py lpg_system/urls.py ~/gaslink_backup_before_notifications/
unzip ~/Downloads/gaslink_notifications_v1.zip -d .
```

Before unzipping, check that `notifications/` does not already exist. If it does, stop and inspect it before replacing any files.

The zip contains ONLY `notifications/`, `templates/notifications/`, and this README.

## 2. In lpg_system/settings.py

Add one line to INSTALLED_APPS (before its closing bracket):

```python
    'notifications.apps.NotificationsConfig',
```

DO NOT change your PostgreSQL or Groq settings.

## 3. In lpg_system/urls.py

Make sure you have `include` imported:

```python
from django.urls import path, include
```

Inside `urlpatterns`, add:

```python
    path('notifications/', include('notifications.urls')),
```

IMPORTANT: If an existing `path('notifications/', ...)` already exists,
REPLACE that existing route with the new `include` route. Do not leave
multiple overlapping routes. Existing website links to `/notifications/`
will then open the new page.

## 4. Create the new PostgreSQL tables

```bash
python manage.py makemigrations notifications
python manage.py migrate
python manage.py check
python manage.py test notifications
python manage.py runserver
```

Open http://127.0.0.1:8000/notifications/ while logged in as a customer.

## 5. Functional demo

- With a demo customer account, open /notifications/. The first opening may
  populate an initial notification for existing recent orders (up to 200).
- Place an LPG order, then revisit /notifications/.
- Update that order's status in the supplier dashboard, revisit the page.
- Verify mark read, mark unread, mark all read, clear read, unread filter.
- Verify the PostgreSQL tables `notifications_notification` and
  `notifications_ordernotificationstate` exist.

The page refresh-checks for new notifications every 12 seconds while open.
This is polling, not WebSocket delivery.

Order creation/status change via Model.save() is detected via Django signals.
For supplier code that uses QuerySet.update(), the notification page and
its status API reconcile the latest 200 customer orders against PostgreSQL.
A long order history (>200) may require a future full-event integration.

## 6. Safe test notification (optional)

Run (replace `YOUR_DEMO_USERNAME`):

```bash
python manage.py shell
```

```python
from django.contrib.auth import get_user_model
from notifications.services import notify_customer
u = get_user_model().objects.get(username="YOUR_DEMO_USERNAME")
notify_customer(u, "GasLink notification test", "This message is stored in PostgreSQL.")
```

## Important scope

- In-app notifications: implemented in this package.
- Real Brevo email: remains separate; SMTP 535 authentication must be fixed.
- Telegram bot: remains separate and is not included.
- No automatic refill reminders are sent yet; later add a scheduled process
  that uses your proven refill prediction engine before notifying customers.

Do not store secrets in screenshots, commits or README files.
