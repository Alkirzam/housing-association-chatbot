from locust import HttpUser, task, between

class TenantBotUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def send_chat_query(self):
        self.client.post("/api/chat", json={
            "user_id": "TNT001",
            "message": "I have a plumbing issue in my bathroom"
        })
