from locust import HttpUser, task, between
import random
import logging

# Configure the logging; you can adjust the logging level and format as needed.
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

class TenantUser(HttpUser):
    wait_time = between(1, 3)
    host = "http://localhost:5000"  # Ensure your API is running on this host

    def post_json(self, endpoint, payload):
        """
        Helper method to make a POST request with JSON data and log the response.
        """
        response = self.client.post(endpoint, json=payload)
        if response.status_code != 200:
            logging.error(f"Request to {endpoint} failed with status code {response.status_code}: {response.text}")
        else:
            logging.info(f"Request to {endpoint} succeeded with status code {response.status_code}")
        return response

    @task(1)
    def ask_rent_question(self):
        payload = {
            "user_id": "TNT001",
            "message": "How do I pay my rent?"
        }
        self.post_json("/api/chat", payload)

    @task(2)
    def report_plumbing_issue(self):
        messages = [
            "There’s a water leak in my kitchen.",
            "The bathroom tap is broken.",
            "The sink is clogged."
        ]
        payload = {
            "user_id": "TNT002",
            "message": random.choice(messages)
        }
        self.post_json("/api/chat", payload)

    @task(2)
    def upload_photo(self):
        payload = {
            "user_id": "TNT003",
            "message": "photo_uploaded:leak123.jpg"
        }
        self.post_json("/api/chat", payload)

    @task(1)
    def switch_language_arabic(self):
        # First task: send command to choose language.
        payload1 = {
            "user_id": "TNT004",
            "message": "اختر اللغة"
        }
        self.post_json("/api/chat", payload1)

        # Second task: confirm by sending "العربية".
        payload2 = {
            "user_id": "TNT004",
            "message": "العربية"
        }
        self.post_json("/api/chat", payload2)

    @task(1)
    def check_status(self):
        payload = {
            "user_id": "TNT005",
            "message": "Check the status of my last report"
        }
        self.post_json("/api/chat", payload)
