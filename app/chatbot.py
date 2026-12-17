# app/chatbot.py

import os
import logging
import uuid
from pathlib import Path

import spacy
import torch
from langdetect import detect, LangDetectException
from sentence_transformers import SentenceTransformer, util
from openai import OpenAI
import requests
import json

from app.database import validate_tenancy, register_tenant, report_issue, get_all_reports

logger = logging.getLogger(__name__)

# Resolve project root (…/HousingChatbot)
ROOT_DIR = Path(__file__).resolve().parent.parent
KB_PATH = ROOT_DIR / "knowledge_base.txt"
DATA_DIR = ROOT_DIR / "data"
UNANSWERED_FILE = DATA_DIR / "unanswered_questions.txt"


class TranslationService:
    """
    Translation service with fallbacks: LibreTranslate → Microsoft Translator → OpenAI.
    """

    def __init__(self):
        # LibreTranslate
        self.libre_translate_url = os.getenv("LIBRE_TRANSLATE_URL", "https://libretranslate.com/translate")
        self.libre_translate_api_key = os.getenv("LIBRE_TRANSLATE_API_KEY", "")

        # Microsoft Translator (Azure)
        self.ms_translator_key = os.getenv("MS_TRANSLATOR_KEY", "")
        self.ms_translator_endpoint = os.getenv("MS_TRANSLATOR_ENDPOINT", "https://api.cognitive.microsofttranslator.com")
        self.ms_translator_location = os.getenv("MS_TRANSLATOR_LOCATION", "global")

        # Supported language codes (used for prompts / names)
        self.supported_languages = {
            "en": "English",
            "ar": "Arabic",
            "fr": "French",
            "es": "Spanish",
            "zh": "Chinese",
            "hi": "Hindi",
            "ru": "Russian",
            "pt": "Portuguese",
            "de": "German",
            "ja": "Japanese",
            "tr": "Turkish",
            "ko": "Korean",
            "it": "Italian",
        }

    def translate(self, text, source_lang="auto", target_lang="en"):
        """
        Translate text using fallbacks.
        """
        if not text:
            return text

        try:
            if source_lang == "auto":
                try:
                    detected = detect(text)
                except LangDetectException:
                    detected = "en"
            else:
                detected = source_lang

            # Don't translate if same language
            if detected == target_lang:
                return text
        except Exception as e:
            logger.debug(f"Language detection skipped/failed: {e}")

        # 1) LibreTranslate
        try:
            result = self._translate_libre(text, source_lang, target_lang)
            if result:
                return result
        except Exception as e:
            logger.warning(f"LibreTranslate failed: {e}")

        # 2) Microsoft Translator
        if self.ms_translator_key:
            try:
                result = self._translate_microsoft(text, source_lang, target_lang)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Microsoft Translator failed: {e}")

        # 3) OpenAI
        try:
            result = self._translate_openai(text, source_lang, target_lang)
            if result:
                return result
        except Exception as e:
            logger.warning(f"OpenAI translation failed: {e}")

        # Fallback to original
        logger.error(f"All translation methods failed for '{text[:30]}…'")
        return text

    def _translate_libre(self, text, source_lang, target_lang):
        if not self.libre_translate_url:
            return None

        payload = {
            "q": text,
            "source": "auto" if source_lang == "auto" else source_lang,
            "target": target_lang,
            "format": "text",
        }
        if self.libre_translate_api_key:
            payload["api_key"] = self.libre_translate_api_key

        headers = {"Content-Type": "application/json"}
        resp = requests.post(self.libre_translate_url, headers=headers, data=json.dumps(payload), timeout=5)
        if resp.status_code == 200:
            return resp.json().get("translatedText", "")
        return None

    def _translate_microsoft(self, text, source_lang, target_lang):
        if not self.ms_translator_key:
            return None

        endpoint = f"{self.ms_translator_endpoint}/translate"
        params = {"api-version": "3.0", "to": target_lang}
        if source_lang != "auto":
            params["from"] = source_lang

        headers = {
            "Ocp-Apim-Subscription-Key": self.ms_translator_key,
            "Ocp-Apim-Subscription-Region": self.ms_translator_location,
            "Content-type": "application/json",
            "X-ClientTraceId": str(uuid.uuid4()),
        }
        body = [{"text": text}]

        resp = requests.post(endpoint, params=params, headers=headers, json=body, timeout=5)
        if resp.status_code == 200:
            return resp.json()[0]["translations"][0]["text"]
        return None

    def _translate_openai(self, text, source_lang, target_lang):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return None

        client = OpenAI(api_key=api_key)
        source_name = self.supported_languages.get(source_lang, "the source language")
        target_name = self.supported_languages.get(target_lang, "the target language")
        system_prompt = (
            f"You are a professional translator. Translate the following text from {source_name} to {target_name}. "
            f"Keep formatting intact. Only return the translated text with no explanations."
        )

        resp = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": text}],
            temperature=0.3,
            max_tokens=1000,
        )
        return resp.choices[0].message.content.strip()


class Chatbot:
    """
    Stateful chatbot that manages tenant interactions.
    """

    # Load heavy models once (class-level singletons)
    spacy_nlp = spacy.load("en_core_web_md")
    sentence_model = SentenceTransformer("paraphrase-MiniLM-L6-v2")

    # Simple in-memory KB cache (shared across instances)
    _kb_cache = {
        "mtime": None,   # last modified time of knowledge_base.txt
        "text": "",
        "chunks": [],
        "embeddings": None,  # torch.Tensor or None
    }

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")
        self.client = OpenAI(api_key=api_key)

        # State
        self.current_state = "LANGUAGE_SELECTION"
        self.current_tenancy = None
        self.issue_description = None
        self.issue_photos = []
        self.new_tenant_info = {}
        self.user_language = "en"
        self.language_selected = False

        # Translator
        self.translator = TranslationService()

        # Load KB (cached)
        self._load_kb_if_needed()

    # ---------- KB handling ----------

    def _load_kb_if_needed(self):
        """
        Load or refresh knowledge base and embeddings if the file changed.
        Avoids calling .size() on numpy arrays (bug fix).
        """
        try:
            mtime = os.path.getmtime(KB_PATH) if KB_PATH.exists() else None
            if mtime != self.__class__._kb_cache["mtime"]:
                text = ""
                chunks = []
                embeddings = None

                if KB_PATH.exists():
                    text = KB_PATH.read_text(encoding="utf-8")
                    chunks = [c.strip() for c in text.split("\n\n") if c.strip()]

                    if chunks:
                        # returns a numpy array/list; we just check len(chunks)
                        emb_np = self.sentence_model.encode(chunks, convert_to_tensor=False)
                        # Torch tensor needed for util.pytorch_cos_sim
                        embeddings = torch.tensor(emb_np) if emb_np is not None and len(chunks) > 0 else None

                # update shared cache
                self.__class__._kb_cache = {
                    "mtime": mtime,
                    "text": text,
                    "chunks": chunks,
                    "embeddings": embeddings,
                }

            # point instance fields to cache
            self.knowledge_text = self._kb_cache["text"]
            self.chunks = self._kb_cache["chunks"]
            self.chunk_embeddings = self._kb_cache["embeddings"]

        except Exception as e:
            logger.exception(f"Error (re)loading KB: {e}")
            self.knowledge_text, self.chunks, self.chunk_embeddings = "", [], None

    # ---------- Public state helpers ----------

    def get_state(self):
        return {
            "current_state": self.current_state,
            "current_tenancy": self.current_tenancy,
            "issue_description": self.issue_description,
            "issue_photos": self.issue_photos,
            "new_tenant_info": self.new_tenant_info,
            "user_language": self.user_language,
            "language_selected": self.language_selected,
        }

    def set_state(self, state):
        self.current_state = state.get("current_state", "MAIN_MENU")
        self.current_tenancy = state.get("current_tenancy")
        self.issue_description = state.get("issue_description")
        self.issue_photos = state.get("issue_photos", [])
        self.new_tenant_info = state.get("new_tenant_info", {})
        self.user_language = state.get("user_language", "en")
        self.language_selected = state.get("language_selected", False)

    # ---------- Core conversation ----------

    def get_response(self, user_message):
        user_message = (user_message or "").strip().lower()
        logger.info("State: %s, Received: %s", self.current_state, user_message)

        # Special states first
        if self.current_state in {"WAITING_FOR_PHOTO", "SUBMIT_REPORT", "UPLOAD_PHOTO"}:
            if self.current_state == "WAITING_FOR_PHOTO":
                return self.handle_waiting_for_photo(user_message)
            if self.current_state == "SUBMIT_REPORT":
                return self.handle_submit_report(user_message)
            if self.current_state == "UPLOAD_PHOTO":
                return self.handle_photo_upload(user_message)

        # Language selection
        if self.current_state == "LANGUAGE_SELECTION":
            return self.handle_language_selection(user_message)

        # Numeric menu
        if user_message in {"1", "2", "3", "4"}:
            command_map = {
                "1": "pay rent",
                "2": "report issue",
                "3": "view reports",
                "4": "ask questions",
            }
            user_message = command_map[user_message]

        # Switch language command
        if user_message == "change language":
            self.current_state = "LANGUAGE_SELECTION"
            return self.get_language_options()

        # Quick command detection in any text
        for command in ["pay rent", "report issue", "view reports", "ask questions"]:
            if command in user_message:
                self.reset_state()
                response, options = self.handle_main_menu(command)
                if self.user_language != "en":
                    try:
                        response = self.translator.translate(response, "en", self.user_language)
                    except Exception as e:
                        logger.error(f"Translation error for response: {e}")
                return response, options

        # Otherwise, translate incoming (if needed) and process by state
        original_message = user_message
        if self.user_language != "en":
            try:
                translated = self.translator.translate(user_message, self.user_language, "en")
                logger.info("Translated %s→en: '%s' -> '%s'", self.user_language, user_message, translated)
                user_message = translated
            except Exception as e:
                logger.error(f"Translation error: {e}")

        response, options = self.process_message(user_message)

        if self.user_language != "en":
            try:
                response = self.translator.translate(response, "en", self.user_language)
                logger.info("Translated response en→%s", self.user_language)
            except Exception as e:
                logger.error(f"Translation error for response: {e}")

        return response, options

    def handle_language_selection(self, user_message):
        language_map = {
            "english": "en",
            "arabic": "ar",
            "العربية": "ar",
            "french": "fr",
            "français": "fr",
            "1": "en",
            "2": "ar",
            "3": "fr",
        }

        if user_message in language_map:
            self.user_language = language_map[user_message]
            self.language_selected = True
            self.current_state = "MAIN_MENU"

            if self.user_language == "en":
                return "Language set to English. How can I help you today?", self.get_main_menu_options()
            if self.user_language == "ar":
                return "تم ضبط اللغة إلى العربية. كيف يمكنني مساعدتك اليوم؟", self.get_main_menu_options()
            if self.user_language == "fr":
                return "Langue définie sur Français. Comment puis-je vous aider aujourd'hui?", self.get_main_menu_options()

        return self.get_language_options()

    def get_language_options(self):
        return (
            "Please select your preferred language: 1 / 2:يرجى اختيار لغتك المفضلة / Veuillez sélectionner votre langue préférée: 3",
            [
                {"text": "English", "value": "1"},
                {"text": "العربية (Arabic)", "value": "2"},
                {"text": "Français (French)", "value": "3"},
            ],
        )

    def get_main_menu_options(self):
        if self.user_language == "ar":
            return [
                {"text": "دفع الإيجار", "value": "1"},
                {"text": "الإبلاغ عن مشكلة", "value": "2"},
                {"text": "عرض التقارير", "value": "3"},
                {"text": "اسأل أسئلة", "value": "4"},
                {"text": "تغيير اللغة", "value": "change language"},
            ]
        if self.user_language == "fr":
            return [
                {"text": "Payer le loyer", "value": "1"},
                {"text": "Signaler un problème", "value": "2"},
                {"text": "Voir les rapports", "value": "3"},
                {"text": "Poser des questions", "value": "4"},
                {"text": "Changer de langue", "value": "change language"},
            ]
        return [
            {"text": "Pay Rent", "value": "1"},
            {"text": "Report Issue", "value": "2"},
            {"text": "View Reports", "value": "3"},
            {"text": "Ask Questions", "value": "4"},
            {"text": "Change Language", "value": "change language"},
        ]

    def handle_main_menu(self, user_message):
        if user_message in {"pay rent", "1"}:
            return "Pay rent at: <a href='https://example.com/pay-rent' target='_blank'>Portal</a>", []
        if user_message in {"report issue", "2"}:
            self.current_state = "VALIDATE_TENANCY_FOR_ISSUE"
            return "Enter your tenancy number to report an issue.", []
        if user_message in {"view reports", "3"}:
            self.current_state = "VALIDATE_TENANCY_FOR_REPORTS"
            return "Enter your tenancy number to view reports.", []
        if user_message in {"ask questions", "4"}:
            self.current_state = "ASK_QUESTION"
            return "What's your question?", []
        return "Choose a main menu option:", self.get_main_menu_options()

    def process_message(self, message):
        try:
            if self.current_state != "MAIN_MENU":
                if message == "cancel":
                    self.reset_state()
                    return "Operation cancelled.", self.get_main_menu_options()

                state_handlers = {
                    "VALIDATE_TENANCY_FOR_REPORTS": lambda: self.handle_validate_tenancy(message, True),
                    "VALIDATE_TENANCY_FOR_ISSUE": lambda: self.handle_validate_tenancy(message),
                    "DESCRIBE_ISSUE": lambda: self.handle_issue_description(message),
                    "CONFIRM_ISSUE": lambda: self.confirm_issue(message),
                    "REGISTER_TENANT": lambda: self.handle_registration(message),
                    "COLLECT_TENANT_INFO": lambda: self.collect_tenant_info(message),
                    "ASK_QUESTION": lambda: self.handle_question(message),
                    "LIVE_AGENT": lambda: ("Connecting to agent...", []),
                }
                handler = state_handlers.get(self.current_state)
                return handler() if handler else ("Unknown state. Resetting.", self.get_main_menu_options())
            else:
                return self.handle_main_menu(message)
        except Exception as e:
            logger.error(f"Processing error: {e}")
            return "An error occurred. Please try again.", self.get_main_menu_options()

    # ---------- Flows ----------

    def handle_validate_tenancy(self, tenancy_number, for_reports=False):
        if validate_tenancy(tenancy_number):
            self.current_tenancy = tenancy_number
            if for_reports:
                return self.show_reports()
            self.current_state = "DESCRIBE_ISSUE"
            return "Tenancy validated. Describe your issue.", []
        else:
            self.current_state = "REGISTER_TENANT"
            return "Tenancy not found. Register as new tenant? (Yes/No)", []

    def handle_registration(self, response):
        if response == "yes":
            self.current_state = "COLLECT_TENANT_INFO"
            self.new_tenant_info = {}
            return "Great! Please provide your Tenancy Number.", []
        if response == "no":
            self.current_state = "MAIN_MENU"
            return "Okay, returning to main menu. Please choose an option:", self.get_main_menu_options()
        return "Please respond with 'Yes' or 'No'.", []

    def handle_issue_description(self, description):
        self.issue_description = description
        self.current_state = "CONFIRM_ISSUE"
        return f"You described the issue as: '{description}'. Is this correct? (Yes/No)", []

    def confirm_issue(self, confirmation):
        if confirmation == "yes":
            self.current_state = "UPLOAD_PHOTO"
            return "Would you like to upload any photos before submitting your issue? (Yes/No)", []
        if confirmation == "no":
            self.current_state = "DESCRIBE_ISSUE"
            return "Please describe the issue again.", []
        return "Please respond with 'Yes' or 'No'.", []

    def show_reports(self):
        try:
            reports = get_all_reports(self.current_tenancy)
            if not reports:
                return "No reports found for your tenancy.", []

            html = """
            <div class="reports-container">
                <div class="reports-header">Your Reports</div>
                <div class="reports-table">
            """
            for r in reports:
                status = r["status"]
                status_class = status.lower().replace(" ", "-")
                html += f"""
                    <div class="report-item">
                        <div class="report-description">{r['description']}</div>
                        <div class="report-status status-{status_class}">"""
                if status == "Visit Scheduled" and r.get("visit_date") and r.get("visit_time"):
                    html += f"""
                            {status}
                            <div class="visit-details">Visit on {r['visit_date']} at {r['visit_time']}</div>
                    """
                else:
                    html += f"{status}"
                html += """
                        </div>
                    </div>
                """

            html += """
                </div>
            </div>
            """
            return html, []
        except Exception as e:
            logger.error(f"Error fetching reports for tenancy {self.current_tenancy}: {e}")
            return "Could not retrieve reports at this time. Please try again later.", []

    # ---------- QA over KB ----------

    def retrieve_context(self, question, top_k=3):
        # Always ensure KB is current
        self._load_kb_if_needed()

        if self.chunk_embeddings is None:
            logger.warning("No valid chunk embeddings available")
            return ""

        if not isinstance(self.chunk_embeddings, torch.Tensor):
            logger.warning("Chunk embeddings is not a tensor")
            return ""

        if self.chunk_embeddings.nelement() == 0:
            logger.warning("Empty chunk embeddings tensor")
            return ""

        try:
            question_embedding = self.sentence_model.encode(question, convert_to_tensor=True)
            cosine_scores = util.pytorch_cos_sim(question_embedding, self.chunk_embeddings)[0]
            if cosine_scores.nelement() == 0:
                logger.warning("Empty cosine scores")
                return ""

            actual_top_k = max(1, min(top_k, len(self.chunks)))
            top_scores, top_indices = torch.topk(cosine_scores, k=actual_top_k)
            for i in range(actual_top_k):
                score = float(top_scores[i].item())
                idx = int(top_indices[i].item())
                logger.info("Top match %s: Score %.4f, Content: %s…", i + 1, score, self.chunks[idx][:50])

            selected = [self.chunks[int(i)] for i in top_indices]
            return "\n\n".join(selected)
        except Exception as e:
            logger.error(f"Error retrieving context: {e}")
            return ""

    def generate_answer(self, question, context, max_retries=2):
        retry = 0
        while retry <= max_retries:
            try:
                system_message = "You are a helpful housing assistant that provides accurate and concise answers."
                if context:
                    system_message += f" Use the following information to answer the question:\n\n{context}"

                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": question},
                    ],
                    temperature=0.7,
                    max_tokens=500,
                )
                answer = response.choices[0].message.content.strip()
                logger.info("Generated answer: %s…", answer[:100])
                return answer
            except Exception as e:
                retry += 1
                logger.error(f"OpenAI API Error (attempt {retry}/{max_retries + 1}): {e}")
                if retry > max_retries:
                    return (
                        "I'm having trouble answering that question right now. "
                        "Please try again later or contact support for assistance."
                    )

    def _log_unanswered(self, question: str):
        """
        Append unanswered question to data/unanswered_questions.txt (no auth required).
        """
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            q = (question or "").strip()
            if q:
                with UNANSWERED_FILE.open("a", encoding="utf-8") as f:
                    f.write(q + "\n")
        except Exception as e:
            logger.error(f"Logging unanswered question failed: {e}")

    def handle_question(self, question):
        context = self.retrieve_context(question)

        # Assess context quality
        has_good_context = False
        try:
            if self.chunk_embeddings is not None and context:
                q_emb = self.sentence_model.encode(question, convert_to_tensor=True)
                scores = util.pytorch_cos_sim(q_emb, self.chunk_embeddings)[0]
                if scores.nelement() > 0:
                    top_score = float(torch.max(scores).item())
                    logger.info(f"Top similarity score for question: {top_score:.4f}")
                    has_good_context = top_score > 0.6
        except Exception as e:
            logger.error(f"Error evaluating context quality: {e}")

        # Generate answer
        answer = self.generate_answer(question, context)

        # Check uncertainty
        uncertain_phrases = [
            "I don't have enough information",
            "I cannot answer",
            "I don't know",
            "I'm not sure",
            "I don't have specific information",
            "I don't have details",
        ]
        is_uncertain = any(p in (answer or "") for p in uncertain_phrases)

        # Log unanswered if needed
        if not has_good_context or is_uncertain:
            self._log_unanswered(question)

        return answer, self.get_main_menu_options()

    # ---------- Photos & reporting ----------

    def handle_photo_upload(self, response):
        if response == "yes":
            self.current_state = "WAITING_FOR_PHOTO"
            return "Please upload your first image.", [{"text": "Upload Photo", "action": "upload_photo"}]
        if response == "no":
            self.issue_photos = []
            self.current_state = "SUBMIT_REPORT"
            return "No photos will be uploaded. Please confirm to submit your report. (Yes/No)", []
        return "I didn't understand that response. Please choose 'Yes' or 'No'.", [
            {"text": "Upload Photo", "action": "upload_photo"}
        ]

    def handle_waiting_for_photo(self, response):
        if response.startswith("photo_uploaded:"):
            const_filename = response.split(":", 1)[1]
            self.issue_photos.append(f"/uploads/{const_filename}")
            return "Would you like to upload another image? (Yes/No)", []
        if response == "no":
            self.current_state = "SUBMIT_REPORT"
            return "Your photos have been saved. Would you like to submit your report now? (Yes/No)", []
        if response == "yes":
            return "Please upload your next image.", [{"text": "Upload Photo", "action": "upload_photo"}]
        return "Please answer 'Yes' or 'No', or upload a photo.", [{"text": "Upload Photo", "action": "upload_photo"}]

    def handle_submit_report(self, response):
        if response == "yes":
            success, issue_id = report_issue(self.current_tenancy, self.issue_description, self.issue_photos)
            if success:
                self.reset_state()
                return "Your issue has been reported successfully! What else can I help you with?", self.get_main_menu_options()
            return "Sorry, there was an error reporting your issue. Please try again.", []
        if response == "no":
            self.reset_state()
            return "Report cancelled. What else can I help you with?", self.get_main_menu_options()
        return "Please respond with 'Yes' or 'No' to submit your report.", []

    # ---------- Registration ----------

    def collect_tenant_info(self, info):
        fields = ["tenancy_number", "name", "address", "postcode", "phone", "email"]
        for field in fields:
            if field not in self.new_tenant_info:
                if field == "tenancy_number" and validate_tenancy(info):
                    return "This tenancy number exists. Use a different number.", []
                self.new_tenant_info[field] = info
                next_index = fields.index(field) + 1
                if next_index < len(fields):
                    return f"Please provide your {fields[next_index].replace('_', ' ').title()}.", []
                else:
                    success, message = register_tenant(self.new_tenant_info)
                    if success:
                        self.current_tenancy = self.new_tenant_info["tenancy_number"]
                        self.current_state = "DESCRIBE_ISSUE"
                        return "Registration successful! Describe your issue.", []
                    else:
                        self.reset_state()
                        return f"Registration failed: {message}", self.get_main_menu_options()
        return "Registration completed.", self.get_main_menu_options()

    # ---------- Utilities ----------

    def reset_state(self):
        logger.info("Full state reset")
        self.current_state = "MAIN_MENU"
        self.current_tenancy = None
        self.issue_description = None
        self.issue_photos = []
        self.new_tenant_info = {}
