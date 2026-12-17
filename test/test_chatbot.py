import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from unittest.mock import patch
import unittest

# Patch spacy.load so that Chatbot can be imported without loading the full model.
from unittest.mock import patch as patch_spacy
with patch_spacy('spacy.load', return_value="dummy_nlp"):
    from app.chatbot import Chatbot

class TestChatbot(unittest.TestCase):

    def setUp(self):
        self.chatbot = Chatbot()
        # Set to LANGUAGE_SELECTION state for language selection tests.
        self.chatbot.current_state = "LANGUAGE_SELECTION"

    @patch('app.chatbot.validate_tenancy', return_value=True)
    def test_language_selection(self, mock_validate):
        # Test language selection prompt when an invalid input is given.
        response, options = self.chatbot.get_response("choose language")
        # Expecting the language options prompt returned by get_language_options.
        self.assertIn("select your preferred language", response.lower(),
                      f"Expected language prompt in response, got: {response}")
        
        # Now choose English.
        response, options = self.chatbot.get_response("english")
        self.assertIn("language set to english", response.lower(),
                      f"Expected confirmation that language is set, got: {response}")
        self.assertEqual(self.chatbot.user_language, "en")
        self.assertTrue(self.chatbot.language_selected)

    @patch('app.chatbot.register_tenant', return_value=(True, "Registration successful!"))
    @patch('app.chatbot.validate_tenancy', return_value=False)
    def test_report_issue_flow_registration(self, mock_validate, mock_register):
        # Switch to MAIN_MENU to start the report issue flow.
        self.chatbot.current_state = "MAIN_MENU"
        response, options = self.chatbot.get_response("report issue")
        self.assertIn("enter your tenancy number", response.lower(),
                      f"Expected prompt for tenancy number, got: {response}")
        
        # Enter a tenancy number that does not exist.
        response, options = self.chatbot.get_response("T123456")
        self.assertIn("register as new tenant", response.lower(),
                      f"Expected registration prompt, got: {response}")
        
        # Respond with "yes" to register.
        response, options = self.chatbot.get_response("yes")
        self.assertIn("please provide your tenancy number", response.lower(),
                      f"Expected prompt to provide tenancy number, got: {response}")
        
        # Provide a new tenancy number.
        response, options = self.chatbot.get_response("123457")
        # Now the chatbot should ask for the next field, i.e. "Name".
        self.assertIn("please provide your name", response.lower(),
                      f"Expected prompt for name, got: {response}")
        
        # Continue registration prompts.
        response, options = self.chatbot.get_response("John Doe")
        self.assertIn("please provide your address", response.lower(),
                      f"Expected prompt for address, got: {response}")
        
        response, options = self.chatbot.get_response("123 Main St")
        self.assertIn("please provide your postcode", response.lower(),
                      f"Expected prompt for postcode, got: {response}")
        
        response, options = self.chatbot.get_response("90210")
        self.assertIn("please provide your phone", response.lower(),
                      f"Expected prompt for phone, got: {response}")
        
        response, options = self.chatbot.get_response("555-1234")
        self.assertIn("please provide your email", response.lower(),
                      f"Expected prompt for email, got: {response}")
        
        # Final registration step.
        response, options = self.chatbot.get_response("john@example.com")
        self.assertIn("registration successful", response.lower(),
                      f"Expected successful registration confirmation, got: {response}")
        # After registration, the state should change to DESCRIBE_ISSUE.
        self.assertEqual(self.chatbot.current_state, "DESCRIBE_ISSUE",
                         f"Expected state DESCRIBE_ISSUE, got: {self.chatbot.current_state}")
        
    @patch('app.chatbot.get_all_reports', return_value=[])
    @patch('app.chatbot.validate_tenancy', return_value=True)
    def test_view_reports_flow(self, mock_validate, mock_get_reports):
        # For viewing reports, start from MAIN_MENU.
        self.chatbot.current_state = "MAIN_MENU"
        response, options = self.chatbot.get_response("view reports")
        self.assertIn("enter your tenancy number", response.lower(),
                      f"Expected prompt for tenancy number to view reports, got: {response}")
        
        # Provide a valid tenancy number.
        response, options = self.chatbot.get_response("T111")
        # If no reports exist, expect a message mentioning no reports (should include 'report').
        self.assertTrue("report" in response.lower(),
                        f"Expected mention of report in the response, got: {response}")
    
    @patch('app.chatbot.Chatbot.generate_answer', return_value="Your rent is $1000.")
    def test_ask_question_flow(self, mock_generate):
        # For asking questions, start from MAIN_MENU.
        self.chatbot.current_state = "MAIN_MENU"
        response, options = self.chatbot.get_response("ask questions")
        self.assertIn("what's your question", response.lower(),
                      f"Expected question prompt, got: {response}")
        self.assertEqual(self.chatbot.current_state, "ASK_QUESTION",
                         f"Expected state ASK_QUESTION, got: {self.chatbot.current_state}")
        
        # Now simulate a user asking a question.
        response, options = self.chatbot.get_response("What is my rent?")
        # Since we patched generate_answer, we expect "Your rent is $1000."
        self.assertEqual(response, "Your rent is $1000.",
                         f"Expected fixed response from patched generate_answer, got: {response}")
        # Verify that after answering, main menu options are returned.
        self.assertTrue(isinstance(options, list) and len(options) > 0,
                        f"Expected options list, got: {options}")

if __name__ == "__main__":
    unittest.main()
