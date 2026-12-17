import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import logging
from app.chatbot import Chatbot  
def simulate_chat():
    logging.basicConfig(level=logging.INFO)
    chatbot = Chatbot()
    test_messages = [
        "choose language",          
        "english",                  
        "report issue",             
        "T123456",                  
        "The tap is leaking in my kitchen.",
        "yes",                      
        "yes",                      
        "photo_uploaded:image1.jpg",
        "no",                       
        "yes",                      
        "view reports"              
    ]
    for msg in test_messages:
        print(f"User: {msg}")
        response, options = chatbot.get_response(msg)
        print(f"Chatbot: {response}")
        if options:
            print("Options:", options)
        print("-" * 50)

if __name__ == "__main__":
    simulate_chat()
