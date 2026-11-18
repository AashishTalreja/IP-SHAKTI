"""
LangGraph node implementations — one function per node.

Each node is: (AgentState) -> dict  (partial state update only).

Call budget (per ip-sakti-langgraph-nodes.md):
  classify_formulation  — 0 LLM calls (pure Python gate tree)
  retrieve              — 0 generation calls (embedding model only)
  generate              — 1 Groq call per active jurisdiction
  score_confidence      — 0 LLM calls (heuristic from state data)
  log_and_serve         — 0 LLM calls (SQLite write + state strip)
"""

from __future__ import annotations

import os
import json
import time
import hashlib
import logging
import concurrent.futures
from typing import Any, Optional

from langchain_core.messages import SystemMessage, HumanMessage
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception

def is_rate_limit(exception: Exception) -> bool:
    err_str = str(exception).lower()
    if "400" in err_str or "json_validate_failed" in err_str:
        return False
    return "429" in err_str or "rate limit" in err_str or "too many requests" in err_str

retry_429 = retry(
    retry=retry_if_exception(is_rate_limit),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=8),
    reraise=True
)

from graph.state import AgentState
from services.classifier import classify_step
from services import retriever as retriever_svc
from services.connector import LiveRegistryConnector
from services import llm_pool
from services import i18n
from services import mongo_store
from services.llm_pool import parse_json_robust, call_json_with_fallback, record_failure, next_active_key
from services.mongo_store import cache_get, cache_set
import re

logger = logging.getLogger("graph.nodes")

# ── LLM config ─────────────────────────────────────────────────────────────────

SIMILARITY_THRESHOLD: float = retriever_svc.SIMILARITY_THRESHOLD
MAX_CLARIFICATION_ATTEMPTS: int = int(os.getenv("MAX_CLARIFICATION_ATTEMPTS", "2"))
# Per-task LLM calls that hybrid retrieval made largely redundant. Each costs one
# Groq call per research task (up to 2 x 6 per query), so they are opt-in.
ENABLE_QUERY_EXPANSION: bool = os.getenv("ENABLE_QUERY_EXPANSION", "false").lower() == "true"
ENABLE_REFERENCE_HOP: bool = os.getenv("ENABLE_REFERENCE_HOP", "false").lower() == "true"
MAX_RESEARCH_TASKS: int = int(os.getenv("MAX_RESEARCH_TASKS", "4"))
# Evidence chunks per task and in total that go into one generation prompt
# (Groq free tier allows 8k tokens/minute, reasoning tokens included).
EVIDENCE_PER_TASK: int = int(os.getenv("EVIDENCE_PER_TASK", "4"))
MAX_EVIDENCE: int = int(os.getenv("MAX_EVIDENCE", "10"))
EVIDENCE_CHARS: int = int(os.getenv("EVIDENCE_CHARS", "1100"))

DISCLOSURE_FIELD_KEYS = [
    "ip_regimes_applicable",
    "patentability_posture",
    "abs_exposure",
    "tkdl_relevance",
    "regulatory_classification",
    "standing_disclaimer",
]

_OUTPUT_LANGUAGES: dict[str, dict[str, str]] = {
    "english": {
        "name": "English",
        "script": "Latin",
        "disclaimer": "This information is provided for educational purposes only and does not constitute legal advice. Consult a qualified IP attorney.",
        "unverified_answer": "UNVERIFIED (not confirmed by the local corpus): I could not generate a reliable answer from the available sources. Please check the source material or rephrase your question.",
        "partial_answer": "Partial evidence was retrieved. The verified corpus is incomplete for some parts of this query.",
        "unverified_prefix": "UNVERIFIED (not confirmed by the local corpus): ",
        "generation_error": "I could not generate a response right now. Please try again or rephrase your IP or regulatory research question.",
    },
    "hindi": {
        "name": "Hindi",
        "script": "Devanagari",
        "disclaimer": "यह जानकारी केवल शैक्षिक उद्देश्यों के लिए है और कानूनी सलाह नहीं है। किसी योग्य बौद्धिक संपदा वकील से परामर्श करें।",
        "unverified_answer": "असत्यापित (स्थानीय संग्रह से पुष्टि नहीं हुई): उपलब्ध स्रोतों के आधार पर विश्वसनीय उत्तर नहीं बनाया जा सका। कृपया स्रोत सामग्री जाँचें या प्रश्न को नए शब्दों में पूछें।",
        "partial_answer": "कुछ साक्ष्य मिले हैं, लेकिन इस प्रश्न के कुछ हिस्सों के लिए सत्यापित संग्रह अधूरा है।",
        "unverified_prefix": "असत्यापित (स्थानीय संग्रह से पुष्टि नहीं हुई): ",
        "generation_error": "अभी उत्तर तैयार नहीं हो सका। कृपया फिर से प्रयास करें या अपना बौद्धिक संपदा अथवा नियामक शोध प्रश्न नए शब्दों में पूछें।",
    },
    "sanskrit": {
        "name": "Sanskrit",
        "script": "Devanagari",
        "disclaimer": "एषा सूचना केवलं शैक्षिकप्रयोजनार्थम् अस्ति, विधिकपरामर्शः नास्ति। योग्यं बौद्धिकसम्पद्विधिज्ञं परामृशन्तु।",
        "unverified_answer": "अप्रमाणितम् (स्थानीयसङ्ग्रहेण न प्रमाणितम्): उपलब्धस्रोतस्सु विश्वसनीयम् उत्तरं निर्मातुं न शक्यते। कृपया स्रोतांसि परीक्ष्य प्रश्नं पुनः पृच्छन्तु।",
        "partial_answer": "केचन प्रमाणानि प्राप्तानि, किन्तु अस्य प्रश्नस्य केषाञ्चित् भागानां कृते सत्यापितः सङ्ग्रहः अपूर्णः अस्ति।",
        "unverified_prefix": "अप्रमाणितम् (स्थानीयसङ्ग्रहेण न प्रमाणितम्): ",
        "generation_error": "अधुना उत्तरं निर्मातुं न शक्यते। कृपया पुनः प्रयतध्वम् अथवा बौद्धिकसम्पदा-विधिसम्बद्धं प्रश्नं पुनः पृच्छन्तु।",
    },
    "bengali": {
        "name": "Bengali",
        "script": "Bengali",
        "disclaimer": "এই তথ্য শুধুমাত্র শিক্ষামূলক উদ্দেশ্যে দেওয়া হয়েছে এবং এটি আইনি পরামর্শ নয়। একজন যোগ্য মেধাস্বত্ব আইনজীবীর পরামর্শ নিন।",
        "unverified_answer": "যাচাই করা হয়নি (স্থানীয় করপাসে নিশ্চিত নয়): উপলব্ধ সূত্র থেকে নির্ভরযোগ্য উত্তর তৈরি করা যায়নি। অনুগ্রহ করে সূত্রগুলি দেখুন বা প্রশ্নটি অন্যভাবে লিখুন।",
        "partial_answer": "কিছু প্রমাণ পাওয়া গেছে, তবে এই প্রশ্নের কিছু অংশের জন্য যাচাইকৃত করপাস অসম্পূর্ণ।",
        "unverified_prefix": "যাচাই করা হয়নি (স্থানীয় করপাসে নিশ্চিত নয়): ",
        "generation_error": "এই মুহূর্তে উত্তর তৈরি করা যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন অথবা আপনার মেধাস্বত্ব বা নিয়ন্ত্রক গবেষণার প্রশ্নটি অন্যভাবে লিখুন।",
    },
    "tamil": {
        "name": "Tamil",
        "script": "Tamil",
        "disclaimer": "இந்தத் தகவல் கல்வி நோக்கங்களுக்காக மட்டுமே வழங்கப்படுகிறது; இது சட்ட ஆலோசனை அல்ல. தகுதியான அறிவுசார் சொத்து வழக்கறிஞரை அணுகவும்.",
        "unverified_answer": "சரிபார்க்கப்படவில்லை (உள்ளூர் தொகுப்பில் உறுதிப்படுத்தப்படவில்லை): கிடைத்த ஆதாரங்களிலிருந்து நம்பகமான பதிலை உருவாக்க முடியவில்லை. ஆதாரங்களைப் பார்க்கவும் அல்லது கேள்வியை வேறு விதமாக எழுதவும்.",
        "partial_answer": "சில ஆதாரங்கள் கிடைத்தன; இந்தக் கேள்வியின் சில பகுதிகளுக்கு சரிபார்க்கப்பட்ட தொகுப்பு முழுமையடையவில்லை.",
        "unverified_prefix": "சரிபார்க்கப்படவில்லை (உள்ளூர் தொகுப்பில் உறுதிப்படுத்தப்படவில்லை): ",
        "generation_error": "இப்போது பதிலை உருவாக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும் அல்லது உங்கள் அறிவுசார் சொத்து அல்லது ஒழுங்குமுறை ஆராய்ச்சி கேள்வியை வேறு விதமாக எழுதவும்.",
    },
    "telugu": {
        "name": "Telugu",
        "script": "Telugu",
        "disclaimer": "ఈ సమాచారం విద్యా ప్రయోజనాల కోసం మాత్రమే; ఇది న్యాయ సలహా కాదు. అర్హత కలిగిన మేధో సంపత్తి న్యాయవాదిని సంప్రదించండి.",
        "unverified_answer": "ధృవీకరించబడలేదు (స్థానిక కార్పస్‌లో నిర్ధారించబడలేదు): అందుబాటులో ఉన్న ఆధారాల నుంచి నమ్మదగిన సమాధానాన్ని రూపొందించలేకపోయాను. దయచేసి మూలాలను పరిశీలించండి లేదా ప్రశ్నను మరో విధంగా అడగండి.",
        "partial_answer": "కొన్ని ఆధారాలు లభించాయి; ఈ ప్రశ్నలోని కొన్ని భాగాలకు ధృవీకరించిన కార్పస్ అసంపూర్ణంగా ఉంది.",
        "unverified_prefix": "ధృవీకరించబడలేదు (స్థానిక కార్పస్‌లో నిర్ధారించబడలేదు): ",
        "generation_error": "ప్రస్తుతం సమాధానాన్ని రూపొందించలేకపోయాను. మళ్లీ ప్రయత్నించండి లేదా మీ మేధో సంపత్తి లేదా నియంత్రణ పరిశోధన ప్రశ్నను మరో విధంగా అడగండి.",
    },
}

_OUTPUT_LANGUAGE_ALIASES = {
    "en": "english",
    "en-in": "english",
    "hi": "hindi",
    "hi-in": "hindi",
    "sa": "sanskrit",
    "sa-in": "sanskrit",
    "bn": "bengali",
    "bn-in": "bengali",
    "ta": "tamil",
    "ta-in": "tamil",
    "te": "telugu",
    "te-in": "telugu",
}


def _output_language(language: str) -> dict[str, str]:
    normalized = (language or "English").strip().lower()
    language_key = _OUTPUT_LANGUAGE_ALIASES.get(normalized, normalized)
    result = _OUTPUT_LANGUAGES.get(language_key)
    if result is None:
        logger.warning("Unsupported output language %r; using English.", language)
        return _OUTPUT_LANGUAGES["english"]
    return result


_BLANKET_REFUSAL = "insufficient evidence to provide a conclusive answer"

from langchain_core.language_models.chat_models import BaseChatModel

def _get_llm(json_mode: bool = False, model_override: str = None, task_type: str = "heavy") -> BaseChatModel:
    """
    task_type:
      heavy  — Groq or AWS (generation)
      fast   — Gemini 3 Flash / Groq for classify/expansion
      light  — Gemini 3 Flash / Groq for validator semantic layer
    """
    import os
    
    # Final generation task respects RESPONSE_PROVIDER
    if task_type == "heavy":
        resp_provider = os.getenv("RESPONSE_PROVIDER", "").strip().lower()
        if resp_provider in ("aws", "bedrock") or os.getenv("USE_AWS", "false").strip().lower() == "true":
            llm, _ = llm_pool.get_aws_llm(json_mode=json_mode, temperature=0)
            return llm
            
    # Auxiliary tasks respect LLM_PROVIDER
    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    
    if provider in ("aws", "bedrock"):
        llm, _ = llm_pool.get_aws_llm(json_mode=json_mode, temperature=0)
        return llm

    llm, _ = llm_pool.get_groq_llm(json_mode=json_mode, model_override=model_override)
    return llm


def _parse_json_robust(raw: str, trace: list, context: str) -> Any:
    return parse_json_robust(raw, trace, context)


# ══════════════════════════════════════════════════════════════════════════════
# 0. detect_intent — 0 LLM calls, rule-based query routing gate
#
#    Runs BEFORE auto_classify. Separates two fundamentally different query
#    types that require different pipeline paths:
#
#    INFORMATIONAL ("what does Section 3(p) say?", "explain the Patents Act")
#       → skip the five-gate classification Q&A entirely
#       → pre-set formulation_category = "informational"
#       → route directly to retrieve → generate
#
#    CLASSIFICATION ("can I patent my chyawanprash formulation?")
#       → proceed through auto_classify → classify_formulation
#       → research with an unknown category if inference is inconclusive
#
#    Without this gate, informational queries can be misrouted through
#    formulation classification before research begins.
# ══════════════════════════════════════════════════════════════════════════════

# Phrases that strongly indicate a plain informational / lookup query.
# Checked as substrings against the lowercased, stripped query.
_INFORMATIONAL_PATTERNS: list[str] = [
    # "what does … say / mean / provide / state"
    "what does",
    "what do",
    # Direct section/article lookups
    "section ",
    "article ",
    "rule ",
    "schedule ",
    # Definitions and explanations
    "what is",
    "what are",
    "define ",
    "definition of",
    "explain ",
    "tell me about",
    "do you know about",
    "know about",
    "describe ",
    "how does",
    "how do",
    # Requirements / procedure lookups
    "requirements for",
    "procedure for",
    "process for",
    "steps for",
    "what are the conditions",
    "what nba",
    "fssai",
    "food safety and standards",
    "food safety rules",
    # Act / treaty / law lookups
    "under the patents act",
    "under the trademarks act",
    "under the designs act",
    "under the geographical indications",
    "under the biodiversity act",
    "under the drugs and cosmetics",
    "under trips",
    "under the cbd",
    # Comparison queries
    "difference between",
    "distinguish between",
    "compare ",
    # IP regime lookups that aren't product-classification questions
    "what protection",
    "what ip",
    "which ip",
    "can i get a patent",
    "can i register",
    "how to file",
    "how to register",
    "filing fee",
    "time limit",
    "validity of",
    "duration of",
    "term of",
    # Relevance/applicability lookups (e.g. T1: "Is TKDL relevant for protecting our formulation?")
    "is tkdl",
    "is tkdl relevant",
    "tkdl relevant",
    "relevant for protecting",
    # Hindi script patterns — common informational query endings
    # H1: "पेटेंट अधिनियम की धारा 3 क्या कहती है?" → "kya kahti hai" / "kya kahta hai"
    "क्या कहती है",
    "क्या कहता है",
    "क्या है",
    "धारा ",          # "dhara" = section
    "अनुच्छेद ",      # "anuchched" = article
    "अधिनियम ",       # "adhiniyam" = act
    "क्या बताता है",
    "समझाइए",         # "samjhaiye" = explain
    "बताइए",          # "bataiye" = tell me
]

# Phrases that strongly indicate the user is asking to *classify* a product.
# These take priority — if both pattern sets match, classification wins.
_CLASSIFICATION_PATTERNS: list[str] = [
    "classify",
    "classification",
    "which category",
    "what category",
    "is it a",
    "is this a",
    "should i classify",
    "how should i classify",
    "type of formulation",
    "kind of formulation",
    "formulation type",
]


# These signals identify a general-information query. It still goes through corpus
# retrieval first; the live-search fallback handles topics outside the corpus.
_OUT_OF_SCOPE_SIGNALS: list[str] = [
    "capital of", "president of", "prime minister of", "population of",
    "weather in", "temperature in", "recipe for", "how to cook",
    "football", "cricket score", "movie review", "song lyrics",
    "write a poem", "write me a poem", "tell me a joke", "joke about",
    "translate this", "translate to", "stock price", "share price",
    "currency rate", "exchange rate", "covid", "coronavirus",
    "election result", "who won", "latest news", "news today",
]


_GREETING_RE = re.compile(
    r"^\s*(?:hi+|hii+|hello+|hey+|hiya|yo|namaste|namaskar|नमस्ते|नमस्कार|good\s+(?:morning|afternoon|evening|day)|"
    r"thanks?(?:\s+you)?|thank\s+you|thx|ok(?:ay)?|cool|great|bye|goodbye|"
    r"who\s+are\s+you|what\s+can\s+you\s+do|what\s+do\s+you\s+do|help|how\s+are\s+you)"
    r"(?:\s+(?:there|sahayak|ip[- ]?shakti|bot|again))?[\s!.?,]*$",
    re.IGNORECASE,
)
_GREETING_REPLY = (
    "Namaste! I'm **IP-SHAKTI Sahayak**, a research assistant for intellectual-property and regulatory "
    "questions about Ayurveda and AYUSH products.\n\n"
    "I can help with:\n"
    "- **Patents** — what is patentable, Section 3(d)/3(p), traditional knowledge, filing abroad\n"
    "- **Trade marks, GI, copyright and designs**\n"
    "- **Biodiversity / ABS** — NBA approvals and benefit sharing for herbal resources\n"
    "- **Regulation** — Drugs & Cosmetics Act and Rules, FSSAI / Ayurveda Aahara, advertising limits\n"
    "- **International** — TRIPS, PCT, CBD, Nagoya Protocol, WIPO GRATK treaty\n\n"
    "Ask a question, or describe your product and I'll work out which rules apply. "
    "Every answer cites the statute it relies on."
)
_GREETING_SUGGESTIONS = (
    "Is traditional knowledge patentable under Section 3(p)?",
    "Do I need NBA approval to patent an invention based on Indian herbs?",
    "What licence do I need to manufacture an Ayurvedic medicine?",
)

# Words that indicate the user is describing their own product/formulation,
# which is when the yes/no classification questionnaire is useful.
_PRODUCT_SIGNAL_RE = re.compile(
    r"\b(?:my|our|we|i)\b.{0,40}\b(?:product|formulation|medicine|drug|oil|cream|lotion|tablet|capsule|churna|"
    r"powder|syrup|tea|extract|supplement|cosmetic|brand|make|making|manufactur\w*|develop\w*|launch\w*|sell\w*)"
    r"|\b(?:formulation|churna|churnam|kwath|asava|arishta|bhasma|vati|ghrita|taila|lehyam|chyawanprash)\b",
    re.IGNORECASE,
)


def detect_intent(state: AgentState) -> dict[str, Any]:
    """
    Zero-cost intent gate: classify the user's query as informational or
    product-classification before any other node runs.

    Returns a partial state update with:
      - query_intent: "informational" | "classification" | "unknown"
      - formulation_category: "informational" if informational (bypasses classification)
      - execution_trace: updated

    If classification state already exists, the intent gate is skipped.
    """
    trace = state.get("execution_trace", [])

    # Don't overwrite classification state that is already present.
    if state.get("pending_clarification") or state.get("formulation_answers"):
        return {}

    query = (state.get("raw_query") or "").strip().lower()

    if not query:
        return {"query_intent": "unknown", "execution_trace": trace}

    # Greetings / small talk get a direct reply — no retrieval, no LLM call.
    if _GREETING_RE.match(query):
        trace.append("[INTENT] Greeting / small talk — replying directly")
        lang = i18n.effective_language(state.get("language"), query)
        welcome = {
            "answer": i18n.GREETING.get(lang, _GREETING_REPLY),
            "follow_up_questions": list(i18n.GREETING_SUGGESTIONS.get(lang, _GREETING_SUGGESTIONS)),
            "standing_disclaimer": None,
        }
        mode = state.get("jurisdiction_mode", "national")
        return {
            "query_intent": "greeting",
            "formulation_category": "informational",
            "pending_clarification": None,
            "overall_status": "GREETING",
            "national_answer": welcome if mode != "international" else None,
            "international_answer": welcome if mode == "international" else None,
            "national_citations": [],
            "international_citations": [],
            "execution_trace": trace,
        }

    # General questions still try the corpus first, then fall back to web search.
    if any(sig in query for sig in _OUT_OF_SCOPE_SIGNALS):
        trace.append("[INTENT] General-information query detected; trying corpus retrieval before web fallback.")
        return {
            "query_intent": "informational",
            "formulation_category": "informational",
            "pending_clarification": None,
            "clarification_attempts": 0,
            "execution_trace": trace,
        }

    # Classification signals take priority (user is explicitly asking to classify)
    if any(pat in query for pat in _CLASSIFICATION_PATTERNS):
        trace.append("[INTENT] Query classified as: product-classification request")
        return {
            "query_intent": "classification",
            "execution_trace": trace,
        }

    # Informational signals — route straight to research, bypass classification.
    if any(pat in query for pat in _INFORMATIONAL_PATTERNS):
        trace.append(
            "[INTENT] Query classified as: informational lookup → "
            "skipping formulation classification, routing to research"
        )
        return {
            "query_intent": "informational",
            # Pre-set category so after_classify routes to "retrieve" immediately
            "formulation_category": "informational",
            "pending_clarification": None,
            "clarification_attempts": 0,
            "execution_trace": trace,
        }

    # The yes/no gate tree only makes sense when the user is describing a product.
    # Anything else that matched no pattern ("hi there, can you help", "patent
    # basics", one-word topics) is treated as a normal question instead of
    # trapping the user in the questionnaire.
    if not _PRODUCT_SIGNAL_RE.search(query):
        trace.append("[INTENT] No product described — treating as an informational question")
        return {
            "query_intent": "informational",
            "formulation_category": "informational",
            "pending_clarification": None,
            "clarification_attempts": 0,
            "execution_trace": trace,
        }

    trace.append("[INTENT] Product described but intent ambiguous — proceeding to classifier")
    return {
        "query_intent": "unknown",
        "execution_trace": trace,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 1a. auto_classify — 0 LLM calls, pure Python keyword matching
#     Detects strong product-type signals in the raw query and pre-fills the
#     gate answers from the query so obvious formulations are classified
#     automatically. Ambiguous cases continue with an unknown category.
# ══════════════════════════════════════════════════════════════════════════════

_CLASSIFIER_SYSTEM = """\
You are an expert intent and formulation classifier for IP-SHAKTI.
First, determine if the user's query is about a specific product/formulation (e.g. asking to classify it, patent it, or determine its category) or if it is purely an informational question about IP law/procedures.
If it is purely informational (e.g. "what is a compulsory license", "how long is a patent valid"), return:
{"is_formulation_query": false, "answers": []}

CRITICAL: If the user provides a specific product, hypothetical scenario, or formulation (e.g., "I've isolated a novel compound from Neem", "my new chyawanprash", "this tablet"), it MUST be classified as a formulation query (`is_formulation_query`: true), even if they ask about the "regulatory path" or "IP path".

If it is about a formulation, extract the answers to 5 specific gate questions.
Return a JSON object with a single key "answers" containing an array of exactly 5 strings ("yes", "no", or "unknown").
Example: {"is_formulation_query": true, "answers": ["yes", "no", "unknown", "unknown", "unknown"]}
Do not guess. If the query does not explicitly or clearly imply the answer, output "unknown".

Q1: Is this formulation exclusively for external use (e.g., a cream, lotion, or hair oil) making no therapeutic or disease-curing claims?
Q2: Is this product consumed strictly as a food or dietary supplement (e.g., Ayurveda-Aahar) with no therapeutic claims, and it is NOT a modified classical Ayurvedic drug or proprietary medicine?
Q3: Does this formulation and its manufacturing method exactly match an authoritative First-Schedule classical text (e.g., Ayurvedic Formulary of India) with absolutely NO modifications to ingredients, ratios, or delivery methods?
Q4: Is this a purified, standardised extract or fraction from a single plant source, standardised to a defined active moiety (i.e., a Phytopharmaceutical)?
Q5: Does this formulation deviate from classical texts (e.g., modified ratio, new delivery method) but still follow Ayurvedic principles (Proprietary Ayurvedic Medicine), with NO new clinical safety or efficacy data generated?
"""

@retry_429
def auto_classify(state: AgentState) -> dict[str, Any]:
    """
    Pre-pass: infer formulation category from the raw query using an LLM.
    Extract answers to the 5 gate questions. If the LLM is unsure, it leaves the gate as 'unknown'.
    """
    trace = state.get("execution_trace", [])

    # Skip if detect_intent already resolved the category (informational route)
    if state.get("query_intent") == "informational":
        return {"execution_trace": trace}

    # Skip when auto_classify already populated inferred answers.
    if state.get("formulation_answers"):
        return {}

    trace.append("[CLASSIFIER] Extracting gate answers from query")
    
    # Short-circuit: sparse queries are unlikely to support reliable category
    # inference; skip the call and let classify_formulation continue as unknown.
    word_count = len((state.get("raw_query") or "").split())
    if word_count < 6:
        trace.append("[CLASSIFIER] Query too short for confident gate inference — skipping LLM pre-pass")
        return {"execution_trace": trace}

    # Use Gemini 3 Flash for extraction; Groq only as fallback.
    parsed = llm_pool.invoke_gemini_json(
        prompt=state.get("raw_query", ""),
        system=_CLASSIFIER_SYSTEM,
    )
    if parsed is None:
        llm = _get_llm(json_mode=True, task_type="fast")
        messages = [
            SystemMessage(content=_CLASSIFIER_SYSTEM),
            HumanMessage(content=state.get("raw_query", ""))
        ]
        response = llm.invoke(messages)
        parsed = _parse_json_robust(response.content, trace, "CLASSIFIER")
    
    if isinstance(parsed, dict):
        if not parsed.get("is_formulation_query", True):
            trace.append("[CLASSIFIER] LLM detected query is purely informational. Bypassing formulation gates.")
            return {
                "query_intent": "informational",
                "formulation_category": "informational",
                "pending_clarification": None,
                "clarification_attempts": 0,
                "execution_trace": trace,
            }
        parsed = parsed.get("answers", [])
    elif isinstance(parsed, list):
        pass # Handle case where LLM just returns the list
    else:
        parsed = []

    if isinstance(parsed, list) and len(parsed) == 5:
        raw_answers = parsed
    else:
        if parsed is not None:
            trace.append(f"[CLASSIFIER] Warning: expected array of 5 answers but got: {parsed}")
        raw_answers = []

    extracted = []
    # Strict fallback validation for Issue 6
    if len(raw_answers) == 5:
        for ans in raw_answers:
            val = str(ans).strip().lower()
            if val in ("yes", "no", "unknown"):
                extracted.append(val)
            else:
                trace.append(f"[CLASSIFIER] LLM hallucinated invalid answer '{val}'. Falling back to deterministic gate.")
                extracted = []
                break
    else:
        trace.append(f"[CLASSIFIER] LLM returned {len(raw_answers)} answers instead of 5. Falling back to deterministic gate.")
        extracted = []

    # Only resolve sequentially up to the first 'unknown'
    valid_prefix = []
    for val in extracted:
        if val in ("yes", "no"):
            valid_prefix.append(val)
        else:
            break
            
    if not valid_prefix:
        return {"execution_trace": trace}

    from services.classifier import classify_step
    resolved, category, _ = classify_step(valid_prefix)

    if resolved:
        trace.append(f"[CLASSIFIER] formulation resolved -> {category}")
        return {
            "formulation_answers": valid_prefix,
            "formulation_category": category,
            "pending_clarification": None,
            "clarification_attempts": 0,
            "execution_trace": trace,
        }

    # Pre-filled answers up to the first unknown
    return {
        "formulation_answers": valid_prefix,
        "execution_trace": trace,
    }



# ══════════════════════════════════════════════════════════════════════════════
# 1b. classify_formulation — 0 LLM calls (inferred category resolution)
#     Runs after auto_classify. If category inference is inconclusive, research
#     continues with category "unknown" rather than asking the user questions.
# ══════════════════════════════════════════════════════════════════════════════

@retry_429
def classify_formulation(state: AgentState) -> dict[str, Any]:
    trace = state.get("execution_trace", [])

    # If auto_classify already resolved the category, we're done.
    if state.get("formulation_category") and state["formulation_category"] not in (None, "classification_failed"):
        return {"execution_trace": trace}

    answers: list[str] = state.get("formulation_answers") or []
    attempts: int = state.get("clarification_attempts", 0)

    calls = state.get("llm_calls_made", 0)
    
    # Retrieval-backed check for Q3 (Classical Text Match)
    if len(answers) == 2:
        trace.append("[CLASSIFIER] Performing retrieval-backed check for Q3 (Classical Text Match)")
        chunks = retriever_svc.retrieve(
            query=state.get("raw_query", ""),
            jurisdiction="national",
            domains=["regulatory", "patent"],
            k=5
        )
        
        if chunks:
            context = "\n\n".join([c["content"] for c in chunks])
            q3_prompt = f"""
            Does the following formulation query exactly match any of the classical Ayurvedic formulations described in the provided texts?
            Query: {state.get("raw_query", "")}
            
            Classical Texts:
            {context}
            
            Answer ONLY "yes", "no", or "unknown". 
            If it's a proprietary mix or mentions ingredients not in the text, answer "no". 
            If the text clearly describes this exact formulation, answer "yes". 
            If unsure, answer "unknown".
            """
            response = (llm_pool.invoke_gemini_text(q3_prompt) or "").strip().lower()
            if not response:
                llm = _get_llm(task_type="fast")
                response = llm.invoke([HumanMessage(content=q3_prompt)]).content.strip().lower()
            calls += 1
            trace.append(f"[CLASSIFIER] Q3 retrieval check returned: {response}")
            
            if response in ("yes", "no"):
                answers.append(response)

    try:
        resolved, category, _ = classify_step(answers)
    except ValueError as e:
        trace.append(f"[CLASSIFIER] Invalid inferred gate answer ({e}); continuing with unknown category.")
        return {
            "formulation_category": "unknown",
            "pending_clarification": None,
            "clarification_attempts": attempts,
            "execution_trace": trace,
            "formulation_answers": answers,
            "llm_calls_made": calls,
        }

    if resolved:
        trace.append(f"[CLASSIFIER] formulation resolved -> {category}")
        return {
            "formulation_category": category,
            "pending_clarification": None,
            "clarification_attempts": attempts,
            "execution_trace": trace,
            "formulation_answers": answers,
            "llm_calls_made": calls,
        }

    trace.append("[CLASSIFIER] Category could not be inferred; continuing with unknown category.")
    return {
        "formulation_category": "unknown",
        "pending_clarification": None,
        "clarification_attempts": attempts,
        "execution_trace": trace,
        "formulation_answers": answers,
        "llm_calls_made": calls,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 2. supervisor — 1 LLM call to decompose query into tasks
# ══════════════════════════════════════════════════════════════════════════════



_SUPERVISOR_SYSTEM = """\
You are the Lead Researcher for IP-SHAKTI.
Decompose the user's query into the minimum number of independent research tasks necessary to answer it, subject to a maximum of 4 tasks. A question about a single provision needs exactly one task. For factual questions outside IP or regulatory law, create one general-information task instead of refusing.

If the user's query is inappropriate, violates safety guidelines, or you must refuse the request, you can express this by setting the "status" field to "cannot_process" and providing a "reason".

A product or formulation description is a valid query even when it is written as a statement rather than a question. Interpret such descriptions as requests for relevant IP and regulatory analysis. Never refuse only because the user did not phrase the message as a question.

Return ONLY a JSON object matching this schema:
{
  "status": "ok" | "cannot_process",
  "reason": "If status is cannot_process, state why. Otherwise omit or set to empty.",
  "tasks": [
    {
      "id": "T1",
      "question": "Concise, keyword-heavy search query (e.g., 'criteria for novelty inventive step industrial applicability patent')",
      "domains": ["regulatory", "patent", "biodiversity", "international_ip", "general"],
      "jurisdiction": "national|international",
      "priority": "high|medium|low"
    }
  ]
}

Ensure you specify "national" or "international" for the jurisdiction correctly based on the domain (e.g., Patents Act is national, WIPO is international).
The "domains" field must be an array containing one or more of the allowed domain strings. Use multiple domains if a question spans across regimes (e.g., both biodiversity and patent). For factual questions outside IP/regulatory law, use ["general"] so the corpus is checked without legal-act filters.
If the user asks about PATENTING or COMMERCIALISING a product based on herbs, plants or Ayurvedic knowledge (e.g. turmeric, neem), include a task for "traditional knowledge not an invention Patents Act 1970 Section 3(p)" and one for "Biological Diversity Act approval access biological resources". Do not just search for the plant name, as legal texts use generalized terms.
CRITICAL: If a user asks about a bare section number (e.g. "Section 3(p)") in the context of patentability, you MUST explicitly include "Patents Act 1970" in the question field unless another Act is named.
Always name the Act/treaty and the section/article number in the question when the user gives them (e.g. "Patents Act 1970 Section 3(d) new form of known substance efficacy").
CRITICAL: The "question" field is passed directly to a hybrid keyword + semantic search engine. It MUST be a concise string of relevant keywords (legal keywords for legal queries, factual subject keywords for general queries). DO NOT use conversational sentences like 'Is the compound patentable?'.
No markdown formatting, just the raw JSON object.
"""

@retry_429
def supervisor(state: AgentState) -> dict[str, Any]:
    trace = state.get("execution_trace", [])

    # ── Decomposition Cache Check ───────────────────────────────────────────
    raw_query = state.get("raw_query", "")
    jurisdiction = state.get("jurisdiction_mode", "both")
    cache_key = hashlib.sha1(f"{raw_query.strip().lower()}|{jurisdiction}".encode()).hexdigest()

    cached = cache_get("decomposition_cache", cache_key)
    if cached and isinstance(cached, dict) and cached.get("tasks"):
        trace.append(f"[SUPERVISOR] Decomposition cache hit ({cache_key[:8]}). {len(cached['tasks'])} tasks.")
        calls = state.get("llm_calls_made", 0)
        return {
            "research_tasks": cached["tasks"],
            "worker_index": 0,
            "task_results": [],
            "llm_calls_made": calls,
            "execution_trace": trace,
        }
    # ─────────────────────────────────────────────────────────────────────────

    trace.append("[SUPERVISOR] Decomposing query into independent research tasks...")
    
    mode = state.get("jurisdiction_mode", "both")
    llm = _get_llm(json_mode=True, task_type="fast")
    messages = [
        SystemMessage(content=_SUPERVISOR_SYSTEM),
        HumanMessage(content=f"Original Query: {state['raw_query']}\nFormulation Category: {state.get('formulation_category', 'unknown')}\nUser requested jurisdiction: {mode}")
    ]
    
    response = llm.invoke(messages)
    parsed = _parse_json_robust(response.content, trace, "SUPERVISOR")
    
    non_question_refusal = False
    if isinstance(parsed, dict) and parsed.get("status") == "cannot_process":
        reason = str(parsed.get("reason", "")).strip()
        normalized_reason = reason.lower()
        non_question_refusal = bool(raw_query.strip()) and any(
            phrase in normalized_reason
            for phrase in ("no question provided", "not a question", "question is missing")
        )
        if non_question_refusal:
            trace.append(
                "[SUPERVISOR] Ignoring non-question formatting refusal; researching the original query."
            )
            parsed = {"tasks": []}
        else:
            trace.append(f"[SUPERVISOR] Refused to process: {reason}")
            calls = state.get("llm_calls_made", 0) + 1
            return {
                "abstain": True,
                "hard_refusal": True,
                "abstain_reason": reason or "Cannot process request",
                "execution_trace": trace,
                "overall_status": "ABSTAIN",
                "research_tasks": [],
                "llm_calls_made": calls
            }
    
    if isinstance(parsed, dict) and "tasks" in parsed:
        parsed = parsed["tasks"]
    elif isinstance(parsed, dict) and len(parsed) == 1 and "status" not in parsed:
        parsed = list(parsed.values())[0]
        
    tasks = parsed if isinstance(parsed, list) else []
        
    valid_tasks = []
    task_results = []
    
    ALLOWED_DOMAINS = {"regulatory", "patent", "biodiversity", "international_ip", "general"}
    
    for i, t in enumerate(tasks):
        if not isinstance(t, dict): continue
        if not t.get("question") or not t.get("jurisdiction"): continue
        
        t["id"] = t.get("id", f"T{i+1}")
        tj = t.get("jurisdiction", "national").lower()
        
        if tj in ["national", "india"]:
            tj = "national"
        elif tj in ["international", "global"]:
            tj = "international"
        else:
            trace.append(f"[SUPERVISOR] Task {t['id']} skipped: unrecognized jurisdiction '{tj}'")
            task_results.append({
                "task_id": t["id"],
                "question": t.get("question", ""),
                "jurisdiction": tj,
                "domains": t.get("domains", []),
                "retrieved_chunks": [],
                "sufficient": False,
                "abstain_reason": f"Task skipped because the LLM assigned an unrecognized jurisdiction '{tj}'."
            })
            continue
            
        t["jurisdiction"] = tj
        
        if mode != "both" and tj != mode:
            trace.append(f"[SUPERVISOR] Task {t['id']} skipped: jurisdiction '{tj}' excluded by user mode '{mode}'")
            task_results.append({
                "task_id": t["id"],
                "question": t.get("question", ""),
                "jurisdiction": tj,
                "domains": t.get("domains", []),
                "retrieved_chunks": [],
                "sufficient": False,
                "abstain_reason": f"Task skipped because it requires {tj} jurisdiction, but user selected {mode} only."
            })
            continue
            
        raw_domains = t.get("domains", [])
        if isinstance(raw_domains, str):
            raw_domains = [raw_domains]
        if not isinstance(raw_domains, list):
            raw_domains = []
            
        valid_domains = [d for d in raw_domains if d in ALLOWED_DOMAINS]
        if not valid_domains:
            trace.append(f"[SUPERVISOR] Task {t['id']} skipped: invalid or empty domains array.")
            task_results.append({
                "task_id": t["id"],
                "question": t.get("question", ""),
                "jurisdiction": tj,
                "domains": [],
                "retrieved_chunks": [],
                "sufficient": False,
                "abstain_reason": "Task skipped because the LLM failed to assign any valid domain tags."
            })
            continue
        elif len(valid_domains) < len(raw_domains):
            # Explicit design choice: If array is partially valid (e.g. ["patent", "garbage"]),
            # we strip the garbage and proceed with the valid tags, rather than abstaining.
            trace.append(f"[SUPERVISOR] Task {t['id']} had invalid domains stripped. Proceeding with: {valid_domains}")
            
        t["domains"] = valid_domains
        t["priority"] = t.get("priority", "medium")
        valid_tasks.append(t)
        
    if len(valid_tasks) > MAX_RESEARCH_TASKS:
        trace.append(f"[SUPERVISOR] Capping {len(valid_tasks)} tasks to {MAX_RESEARCH_TASKS}.")
        valid_tasks = valid_tasks[:MAX_RESEARCH_TASKS]

    # In "both" mode each jurisdiction gets its own isolated answer, so make sure
    # neither one is generated with zero research tasks behind it.
    if valid_tasks and mode == "both":
        for j in ("national", "international"):
            if not any(t["jurisdiction"] == j for t in valid_tasks):
                valid_tasks.append({
                    "id": f"T{len(valid_tasks) + 1}",
                    "question": state["raw_query"],
                    "domains": ["international_ip" if j == "international" else "general"],
                    "jurisdiction": j,
                    "priority": "medium",
                })
                trace.append(f"[SUPERVISOR] Added fallback {j} task so both jurisdictions are researched.")

    if not valid_tasks:
        trace.append("[SUPERVISOR] Task decomposition failed or empty, using fallback task.")
        valid_tasks = [{
            "id": "T1",
            "question": state["raw_query"],
            "domains": (
                ["regulatory", "patent", "biodiversity", "international_ip", "general"]
                if non_question_refusal
                else ["general"]
            ),
            "jurisdiction": mode if mode != "both" else "national",
            "priority": "high"
        }]
        if mode == "both":
            valid_tasks.append({
                "id": "T2",
                "question": state["raw_query"],
                "domains": ["general"],
                "jurisdiction": "international",
                "priority": "high"
            })
            
    trace.append(f"[SUPERVISOR] Generated {len(valid_tasks)} tasks.")
    calls = state.get("llm_calls_made", 0) + 1
    
    if valid_tasks:
        cache_set("decomposition_cache", cache_key, {"tasks": valid_tasks}, ttl_s=86400)
        trace.append(f"[SUPERVISOR] Cached decomposition for {cache_key[:8]}.")

    return {
        "research_tasks": valid_tasks,
        "worker_index": 0,
        "task_results": task_results,
        "llm_calls_made": calls,
        "execution_trace": trace
    }


# ══════════════════════════════════════════════════════════════════════════════
# 2.0  Parallel worker runner — all tasks execute concurrently
# ══════════════════════════════════════════════════════════════════════════════
import concurrent.futures as _cf
import copy

def _run_single_worker(task: dict, base_state: dict) -> dict:
    """
    Execute one research task in isolation. Returns the updated state slice
    so the parallel orchestrator can merge results.
    """
    # Build a minimal per-task state so worker() can read what it needs
    per_state = dict(base_state)
    per_state["research_tasks"] = [task]
    per_state["worker_index"] = 0
    per_state["task_results"] = []
    per_state["execution_trace"] = []
    result = worker(per_state)
    return result


# ══════════════════════════════════════════════════════════════════════════════
# 2.1 worker — 0 generation calls, embedding only
# ══════════════════════════════════════════════════════════════════════════════

def worker(state: AgentState) -> dict[str, Any]:
    trace = state.get("execution_trace", [])
    tasks = state.get("research_tasks", [])
    idx = state.get("worker_index", 0)
    calls = state.get("llm_calls_made", 0)
    
    if idx >= len(tasks):
        return {}
        
    task = tasks[idx]

    # --- QUERY EXPANSION (optional; hybrid BM25+dense retrieval covers most of what it added) ---
    exp_cache_key = hashlib.sha1(task['question'].strip().lower().encode()).hexdigest()
    cached_exp = cache_get("expansion_cache", exp_cache_key)
    if not ENABLE_QUERY_EXPANSION:
        expansion_result = ""
    elif cached_exp and isinstance(cached_exp, dict) and cached_exp.get("keywords"):
        expansion_result = cached_exp["keywords"]
        trace.append(f"[WORKER] Expansion cache hit ({exp_cache_key[:8]}).")
    else:
        exp_schema = '{"keywords": "<comma-separated list>"}'
        exp_prompt = (f"You are an expert researcher. Expand the following task question into "
                      f"5-8 highly relevant concepts and search keywords. For legal questions, include "
                      f"relevant legal concepts or section numbers (e.g. 'patentability', 'section 3(p)', "
                      f"'novelty', 'traditional knowledge'); for general factual questions, keep terms "
                      f"focused on the subject itself. "
                      f"to improve vector retrieval.\n"
                      f"Question: {task['question']}\n"
                      f"Return JSON: {exp_schema}")
        parsed_exp, exp_provider = call_json_with_fallback(
            prompt=exp_prompt,
            schema=exp_schema,
            trace=trace,
            context=f"EXPANSION-{task['id']}",
        )
        if parsed_exp and parsed_exp.get("keywords"):
            expansion_result = parsed_exp["keywords"]
            cache_set("expansion_cache", exp_cache_key, {"keywords": expansion_result}, ttl_s=86400)
            calls += 1
            trace.append(f"[WORKER] Query expansion via {exp_provider}: {expansion_result[:60]}")
        else:
            expansion_result = ""
            trace.append(f"[WORKER] Query expansion skipped (provider={exp_provider}); using raw question.")
    expanded_query = f"{task['question']} {expansion_result}".strip()
    # -------------------------------------------------------------------------
    
    trace.append(f"[WORKER] Executing {task['id']} ({task['jurisdiction']}): {task['question'][:40]}...")
    
    chunks = retriever_svc.retrieve(
        query=expanded_query, 
        jurisdiction=task["jurisdiction"], 
        formulation_category=state.get("formulation_category"),
        domains=task.get("domains", [])
    )
    
    # ── Bounded Agentic Retrieval Sub-Loop ──
    # max_hops=1: hop 0 is the initial retrieval; one follow-up hop is
    # allowed. Hops 2-3 rarely add distinct chunks but always cost an
    # extra Groq call. Cut to 1 to reduce latency by ~12-18 s per request.
    max_hops = 1 if ENABLE_REFERENCE_HOP else 0
    hop = 0
    all_chunks = {c["chunk_id"]: c for c in chunks}
    unresolved = list(state.get("unresolved_references") or [])

    while hop < max_hops:
        hop += 1
        if not all_chunks:
            break
            
        context = "\n\n".join([c["content"] for c in all_chunks.values()])
        
        hop_schema = '{"missing_references": ["<ref1>", "<ref2>"]}'
        hop_prompt = f"""Given the task and current evidence, list any specific legal references (act name + section, or case citation) that are needed but missing. Return JSON only.

Task: {task['question']}
Evidence chunks: {[c.get('metadata', {}).get('act_name', 'Unknown') + ' §' + str(c.get('metadata', {}).get('section_or_article', '')) for c in list(all_chunks.values())[:5]]}

Return JSON: {hop_schema}"""

        parsed, provider = call_json_with_fallback(
            prompt=hop_prompt,
            schema=hop_schema,
            trace=trace,
            context=f"WORKER-{task['id']}-HOP{hop}",
        )
        missing = (parsed or {}).get("missing_references", [])
        trace.append(f"[WORKER] Hop {hop} missing refs via {provider}: {missing}")

        if not missing or provider == "SKIPPED_TRANSIENT":
            break  # do NOT abort task; sub-loop ends cleanly
            
        # Retrieve additional chunks for the missing references
        from services.knowledge_graph import resolve_reference
        new_chunks_found = False
        for ref in missing:
            doc_ids = resolve_reference(ref)
            if not doc_ids:
                if ref not in unresolved:
                    unresolved.append(ref)
                continue

            ref_chunks = retriever_svc.retrieve(
                query=ref,
                jurisdiction=task["jurisdiction"],
                formulation_category=state.get("formulation_category"),
                domains=task.get("domains", []),
                k=3 # Only top 3 for specific references
            )
            for rc in ref_chunks:
                # Optional: enforce jurisdiction boundary by checking rc["metadata"]["jurisdiction"] == task["jurisdiction"]
                if rc["metadata"].get("jurisdiction") != task["jurisdiction"]:
                    if ref not in unresolved:
                        unresolved.append(f"{ref} (Cross-jurisdiction)")
                    continue
                    
                if rc["chunk_id"] not in all_chunks:
                    all_chunks[rc["chunk_id"]] = rc
                    new_chunks_found = True
                    
        if not new_chunks_found:
            trace.append(f"[WORKER] Hop {hop} retrieved no new distinct chunks. Sub-loop terminating.")
            break
            
    final_chunks = list(all_chunks.values())
    
    sufficient, reason = retriever_svc.is_sufficient_coverage(final_chunks, task['question'])
    
    sims = [c.get("similarity") for c in final_chunks if c.get("similarity") is not None]
    max_sim = round(max(sims), 4) if sims else 0.0
    mean_sim = round(sum(sims) / len(sims), 4) if sims else 0.0
    relevant_count = sum(1 for s in sims if s >= SIMILARITY_THRESHOLD)
    
    result = {
        "task_id": task["id"],
        "question": task["question"],
        "jurisdiction": task["jurisdiction"],
        "domains": task.get("domains", []),
        "retrieved_chunks": final_chunks,
        "max_similarity": max_sim,
        "mean_similarity": mean_sim,
        "relevant_chunk_count": relevant_count,
        "sufficient": sufficient,
        "abstain_reason": reason if not sufficient else None
    }
    
    trace.append(f"[WORKER] {task['id']} retrieved {len(final_chunks)} chunks ({hop} reference hops). Sufficient: {sufficient}")
    if not sufficient:
        # Fix 2: distinguish zero-content vs errored retrieval
        if len(final_chunks) == 0:
            trace.append(f"[WORKER] {task['id']} — INSUFFICIENT reason: no chunks retrieved at all (corpus gap, not a call error).")
        else:
            trace.append(f"[WORKER] {task['id']} — INSUFFICIENT reason: {reason}")
    
    current_results = list(state.get("task_results", []))
    current_results.append(result)
    
    return {
        "task_results": current_results,
        "worker_index": idx + 1,
        "execution_trace": trace,
        "llm_calls_made": calls,
        "unresolved_references": unresolved,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 2.15  parallel_worker — runs ALL tasks concurrently, replaces sequential loop
# ══════════════════════════════════════════════════════════════════════════════

def parallel_worker(state: AgentState) -> dict[str, Any]:
    """
    Fan out all research tasks in parallel (ThreadPoolExecutor) and merge
    results.  Replaces the sequential worker-loop in the LangGraph graph.
    Wall-clock time = slowest single task instead of sum of all tasks.
    """
    tasks = state.get("research_tasks", [])
    trace = list(state.get("execution_trace", []))
    existing_results = list(state.get("task_results", []))  # pre-skipped tasks from supervisor
    total_calls = state.get("llm_calls_made", 0)
    unresolved = list(state.get("unresolved_references") or [])

    if not tasks:
        trace.append("[PARALLEL_WORKER] No tasks to run.")
        return {"task_results": existing_results, "execution_trace": trace}

    trace.append(f"[PARALLEL_WORKER] Launching {len(tasks)} tasks concurrently.")

    # Build base state without per-run fields
    base_state = dict(state)

    futures_map: dict = {}
    with _cf.ThreadPoolExecutor(max_workers=min(len(tasks), 10)) as pool:
        for task in tasks:
            f = pool.submit(_run_single_worker, task, base_state)
            futures_map[f] = task["id"]

        for f in _cf.as_completed(futures_map):
            task_id = futures_map[f]
            try:
                result = f.result()
                # Merge task_results
                new_results = result.get("task_results", [])
                existing_results.extend(new_results)
                # Merge traces
                trace.extend(result.get("execution_trace", []))
                # Each worker starts from the base count, so add only its own calls.
                total_calls += result.get("llm_calls_made", 0) - state.get("llm_calls_made", 0)
                unresolved.extend(r for r in result.get("unresolved_references", []) if r not in unresolved)
            except Exception as exc:
                trace.append(f"[PARALLEL_WORKER] Task {task_id} raised exception: {exc}")

    trace.append(f"[PARALLEL_WORKER] All tasks done. {len(existing_results)} results collected.")
    return {
        "task_results": existing_results,
        "worker_index": len(tasks),   # mark loop as complete
        "llm_calls_made": total_calls,
        "unresolved_references": unresolved,
        "execution_trace": trace,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 2.2 evidence_verification — evaluates task results and builds flat chunk arrays
# ══════════════════════════════════════════════════════════════════════════════

def evidence_verification(state: AgentState) -> dict[str, Any]:
    trace = state.get("execution_trace", [])
    results = state.get("task_results", [])

    if state.get("hard_refusal"):
        trace.append("[GATE] Preserving the upstream safety refusal; web fallback is skipped.")
        return {
            "overall_status": "ABSTAIN",
            "abstain": True,
            "abstain_reason": state.get("abstain_reason") or "This request cannot be processed.",
            "verified_tasks": [],
            "insufficient_tasks": [],
            "task_results": [],
            "retrieved_chunks_national": [],
            "retrieved_chunks_international": [],
            "execution_trace": trace,
        }

    trace.append(f"[GATE] Verifying evidence across {len(results)} tasks...")
    
    sufficient_count = sum(1 for r in results if r["sufficient"])
    
    unresolved = state.get("unresolved_references", [])
    if not results:
        overall_status = "ABSTAIN"
    elif sufficient_count == len(results):
        overall_status = "VERIFIED"
        if len(unresolved) > 0:
            overall_status = "PARTIAL"
            trace.append(f"[GATE] Downgraded to PARTIAL: {len(unresolved)} unresolved references found.")
    elif sufficient_count > 0:
        overall_status = "PARTIAL"
        if len(unresolved) > 0:
            trace.append(f"[GATE] Maintained PARTIAL: {len(unresolved)} unresolved references found.")
    else:
        overall_status = "ABSTAIN"
        
    trace.append(f"[GATE] Overall status: {overall_status} ({sufficient_count}/{len(results)} tasks sufficient)")
    
    nat_chunks = []
    int_chunks = []
    seen_ids = set()
    
    for r in results:
        for c in r["retrieved_chunks"]:
            if c["chunk_id"] not in seen_ids:
                seen_ids.add(c["chunk_id"])
                if r["jurisdiction"] == "national":
                    nat_chunks.append(c)
                else:
                    int_chunks.append(c)
                    
    verified_tasks = [r for r in results if r["sufficient"]]
    insufficient_tasks = [r for r in results if not r["sufficient"]]
    
    query = state.get("raw_query", "").lower()
    if "case law" in query or "cases" in query or "judgment" in query:
        has_case_law = any(
            "case" in c.get("metadata", {}).get("source_type", "").lower() or 
            "judgment" in c.get("metadata", {}).get("source_type", "").lower() or
            "case" in c.get("metadata", {}).get("act_name", "").lower()
            for c in nat_chunks + int_chunks
        )
        if not has_case_law and overall_status == "VERIFIED":
            overall_status = "PARTIAL"
            trace.append("[GATE] Downgraded to PARTIAL: Query requires case law, but none was retrieved.")
                    
    return {
        "overall_status": overall_status,
        "abstain": overall_status == "ABSTAIN",
        "abstain_reason": "Failed to retrieve sufficient evidence for any research tasks." if overall_status == "ABSTAIN" else None,
        "verified_tasks": verified_tasks,
        "insufficient_tasks": insufficient_tasks,
        "retrieved_chunks_national": nat_chunks,
        "retrieved_chunks_international": int_chunks,
        "execution_trace": trace
    }


# ══════════════════════════════════════════════════════════════════════════════
# 3. generate — 1 Groq call per active jurisdiction, NEVER blended
# ══════════════════════════════════════════════════════════════════════════════

_ANSWER_SYSTEM = """\
You are IP-SHAKTI Sahayak, a legal research assistant for Indian and international intellectual-property and regulatory law, focused on Ayurveda / AYUSH products.
You are answering for the {jurisdiction_label} jurisdiction ONLY. Do not discuss the other jurisdiction's law.
{category_instruction}
HOW TO ANSWER
1. Open with a direct one- or two-sentence answer to the question (the rule, or yes/no with the key condition). Then explain.
2. Ground every legal statement in the CORPUS EVIDENCE and cite it inline with its tag, e.g. "...is not an invention [E2]." Cite only tags that appear in the evidence. Never invent acts, section numbers or tags.
3. Name the act and section/article from the evidence header, and quote or closely paraphrase the operative statutory words.
4. If the evidence does not cover part of the question, say so plainly. For that part you may use WEB EVIDENCE, citing it as [W1] etc. and marking it "(unverified web source)", or widely known general information marked "(not verified in corpus)".
5. If there is NO corpus evidence at all, begin the answer with "UNVERIFIED:" and keep it short and cautious.
6. Use short markdown paragraphs or bullets, roughly 120-350 words. No "Conclusion" heading, no legal-advice disclaimer (one is added separately), and no follow-up questions inside "answer" (they go in "follow_up_questions").
7. Never state a legal requirement (licence type, authority, rule number) that is not in the evidence as if it were verified.
8. If VALIDATION FEEDBACK is given, fix exactly the flagged problem and keep everything else that was supported.
{language_instruction}
Return ONLY a JSON object, no code fences:
{{"answer": "<markdown answer with inline [E#] citations>", "follow_up_questions": ["<short follow-up the user may ask next>", "<another>"]}}"""

_CATEGORY_GUIDANCE = {
    "cosmetic": "external-use cosmetic with no therapeutic claim (Drugs and Cosmetics Act/Rules cosmetic provisions)",
    "ayurveda_aahar": "Ayurveda Aahara / food product without therapeutic claims (Food Safety and Standards Act and FSSAI regulations)",
    "classical": "classical Ayurvedic drug made exactly per an authoritative First-Schedule text (Section 3(a) Drugs and Cosmetics Act)",
    "phytopharmaceutical": "phytopharmaceutical drug: purified, standardised single-plant extract (Drugs and Cosmetics Rules)",
    "proprietary": "patent or proprietary Ayurvedic medicine (Section 3(h) Drugs and Cosmetics Act, Rule 158-B)",
    "new_drug": "new drug requiring pre-clinical and clinical data",
}

_CITE_GROUP_RE = re.compile(r"\[\s*((?:E|W)\s*\d+(?:\s*[,;]\s*(?:E|W)?\s*\d+)+)\s*\]")
_CITE_RE = re.compile(r"\[\s*(E|W)\s*(\d+)\s*\]")  # tolerates "[ E2 ]"
_FOLLOWUP_SECTION_RE = re.compile(r"\n\s*(?:#+\s*|\*\*)?(?:suggested\s+)?follow[\s\-\u2011]?up questions?\b", re.IGNORECASE)


def _collect_evidence(tasks: list[dict]) -> list[dict]:
    """Ordered, de-duplicated corpus chunks used for one generation call.
    Index i in this list is citation tag E{i+1} — prompt and citation list share it."""
    out, seen = [], set()
    for t in tasks:
        if not t.get("sufficient"):
            continue
        for c in (t.get("retrieved_chunks") or [])[:EVIDENCE_PER_TASK]:
            if c["chunk_id"] not in seen and len(out) < MAX_EVIDENCE:
                seen.add(c["chunk_id"])
                out.append(c)
    return out


def _evidence_status(tasks: list[dict]) -> str:
    if tasks and all(t.get("sufficient") for t in tasks):
        return "VERIFIED"
    if any(t.get("sufficient") for t in tasks):
        return "PARTIAL"
    return "NONE"


def _build_context(tasks: list[dict], live_evidence: list[dict] = None, unresolved_references: list[str] = None) -> str:
    parts = [f"EVIDENCE STATUS: {_evidence_status(tasks)}", "", "RESEARCH TASKS:"]
    for t in tasks:
        parts.append(f"- {t.get('task_id')} ({'covered by corpus' if t.get('sufficient') else 'NO corpus evidence'}): {t.get('question')}")

    evidence = _collect_evidence(tasks)
    parts.append("\nCORPUS EVIDENCE:" if evidence else "\nCORPUS EVIDENCE: none")
    for i, c in enumerate(evidence, 1):
        m = c.get("metadata", {})
        pages = f"pp. {m.get('page_start', '?')}-{m.get('page_end', '?')}"
        parts.append(f"[E{i}] {m.get('act_name', 'Unknown')} | {m.get('section_or_article', '')} | {pages}")
        parts.append((c.get("content") or "")[:EVIDENCE_CHARS].strip() + "\n")

    if live_evidence:
        parts.append("WEB EVIDENCE (not verified by the corpus):")
        for i, ev in enumerate(live_evidence, 1):
            parts.append(f"[W{i}] {ev.get('title', '')} - {ev.get('url', '')}\n{(ev.get('evidence') or '')[:600]}\n")

    if unresolved_references:
        parts.append("REFERENCES MENTIONED BUT NOT RETRIEVED (acknowledge if needed):")
        parts.extend(f"- {r}" for r in unresolved_references)
    return "\n".join(parts)


def _extract_citations(chunks: list[dict], jurisdiction: str, cited: Optional[set] = None) -> list[dict]:
    """Build Citation dicts from the evidence list. Uses document_id — never source_pdf_path."""
    toc_map = _load_toc_map()
    citations = []
    for idx, c in enumerate(chunks):
        doc_id = c["document_id"]
        sec = c["metadata"].get("section_or_article", "")
        page_start = c["metadata"].get("page_start", 1)
        if doc_id in toc_map and sec in toc_map[doc_id]:
            page_start = toc_map[doc_id][sec]
        citations.append({
            "index": idx + 1,
            "document_id": doc_id,
            "act_id": c["metadata"].get("act_id", ""),
            "act_name": c["metadata"].get("act_name", ""),
            "section_or_article": sec,
            "page_start": page_start,
            "page_end": c["metadata"].get("page_end", 1),
            "chunk_id": c["chunk_id"],
            "version": c["metadata"].get("version", ""),
            "jurisdiction": jurisdiction,
            "snippet": _strip_header(c.get("content", ""))[:240].replace("\n", " "),
            "cited": bool(cited and (idx + 1) in cited),
        })
    return citations


_toc_cache: dict = {}


def _load_toc_map() -> dict:
    if "data" not in _toc_cache:
        path = os.path.join(os.path.dirname(__file__), "..", "toc_map.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                _toc_cache["data"] = json.load(f)
        except (OSError, json.JSONDecodeError):
            _toc_cache["data"] = {}
    return _toc_cache["data"]


def _strip_header(content: str) -> str:
    """Drop the 'Act | Section' line that ingest prepends to each chunk."""
    first, _, rest = (content or "").partition("\n")
    return rest if " | " in first and rest else content


def _sanitize_citations(text: str, n_corpus: int, n_web: int) -> tuple[str, set]:
    """Normalise [E1, E2] -> [E1][E2], drop tags that point at no evidence,
    and return the set of corpus indices actually cited."""
    def split_group(m):
        tags, prefix = [], "E"
        for tok in re.split(r"\s*[,;]\s*", m.group(1)):
            tok = tok.replace(" ", "")
            if tok[0] in "EW":
                prefix, tok = tok[0], tok[1:]
            tags.append(f"[{prefix}{tok}]")
        return "".join(tags)

    text = _CITE_GROUP_RE.sub(split_group, text)
    cited = set()

    def check(m):
        kind, n = m.group(1), int(m.group(2))
        limit = n_corpus if kind == "E" else n_web
        if 1 <= n <= limit:
            if kind == "E":
                cited.add(n)
            return f"[{kind}{n}]"
        return ""

    return _CITE_RE.sub(check, text), cited


def _recover_answer(raw: str) -> Optional[str]:
    """Best-effort answer text when the model's JSON is malformed."""
    raw = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(raw[start:end + 1])
            if isinstance(obj, dict) and obj.get("answer"):
                return str(obj["answer"])
        except json.JSONDecodeError:
            pass
        m = re.search(r'"answer"\s*:\s*"((?:[^"\\]|\\.)*)', raw, re.DOTALL)
        if m:
            try:
                return json.loads(f'"{m.group(1)}"')
            except json.JSONDecodeError:
                return m.group(1).replace("\\n", "\n")
    if len(raw) > 40 and not raw.startswith("{"):
        return raw
    return None


def _invoke_answer(llm, system: str, human_msg: str) -> dict:
    """One generation call → fields dict with a non-empty string "answer"."""
    response = llm.invoke([SystemMessage(content=system), HumanMessage(content=human_msg)])
    raw = getattr(response, "content", "") or ""
    parsed = _parse_json_robust(raw, None, "GENERATE")
    fields = parsed if isinstance(parsed, dict) else {}
    if not str(fields.get("answer", "")).strip():
        recovered = _recover_answer(raw)
        if recovered:
            fields["answer"] = recovered
    if not isinstance(fields.get("answer"), str):
        fields["answer"] = json.dumps(fields["answer"], ensure_ascii=False) if fields.get("answer") else ""
    if not fields["answer"].strip():
        fields["answer"] = (
            "UNVERIFIED: I could not generate a reliable answer from the available sources. "
            "Please try rephrasing the question around a specific act, section or product."
        )
    # Models sometimes repeat the follow-ups inside the answer; they're shown separately.
    fields["answer"] = _FOLLOWUP_SECTION_RE.split(fields["answer"])[0].rstrip()
    return fields


@retry_429
def _call_groq(
    query: str,
    formulation_category: str,
    jurisdiction: str,
    tasks: list[dict],
    live_evidence: list[dict] = None,
    unresolved_references: list[str] = None,
    language: str = "en",
    validation_feedback: str = None,
) -> tuple[dict, list[dict]]:
    """Single LLM call for one jurisdiction. Returns (answer_fields, citations)."""
    llm = _get_llm(json_mode=True, task_type="heavy")

    # A question typed in an Indian script is answered in that language even when
    # the UI language is still set to English.
    language = i18n.effective_language(language, query)
    language_instruction = ""
    if language != "English":
        language_instruction = (
            f"MANDATORY OUTPUT LANGUAGE: Write every user-facing value (answer, follow-up questions, headings, "
            f"evidence-gap notices) in {language}. Do not answer in English. Keep JSON keys in English, and keep "
            "act names, section numbers, citation tags and quoted statutory text in their original form."
        )
    category_instruction = ""
    if formulation_category in _CATEGORY_GUIDANCE:
        category_instruction = (
            f"The user's product has been classified as: {_CATEGORY_GUIDANCE[formulation_category]}. "
            "Cover the regulatory pathway for that category and, where relevant, IP options and access/benefit-sharing obligations.\n"
        )
    system = _ANSWER_SYSTEM.format(
        jurisdiction_label="national (India)" if jurisdiction == "national" else "international (treaties)",
        category_instruction=category_instruction,
        language_instruction=language_instruction,
    )

    evidence = _collect_evidence(tasks)
    live_evidence = live_evidence or []
    context = _build_context(tasks, live_evidence, unresolved_references)
    human_msg = f"QUESTION: {query}\n\n{context}"
    if validation_feedback:
        human_msg += f"\n\nVALIDATION FEEDBACK ON YOUR PREVIOUS ANSWER:\n{validation_feedback}"
    # Instructions repeated at the end of the message are followed far more reliably
    # than the same rules in the system prompt (measured: language drift and missing
    # citations both dropped).
    if evidence:
        human_msg += "\n\nCite the corpus evidence inline as [E1], [E2] right after each legal statement it supports."
    if language != "English":
        human_msg += (
            f'\n\nWrite the "answer" and "follow_up_questions" values in {language}, not English. '
            "Keep the citation tags exactly as written in the evidence, in Latin letters: [E1], [E2]."
        )

    fields = _invoke_answer(llm, system, human_msg)
    answer, cited = _sanitize_citations(fields["answer"], len(evidence), len(live_evidence))

    if evidence and not cited:
        # The corpus had evidence but the answer cites none of it: retry once.
        retry = _invoke_answer(llm, system, human_msg + (
            "\n\nYOUR PREVIOUS ANSWER CITED NONE OF THE CORPUS EVIDENCE. Rewrite it: base the legal "
            "statements on the evidence above and cite each one inline with its [E#] tag."
        ))
        retry_answer, retry_cited = _sanitize_citations(retry["answer"], len(evidence), len(live_evidence))
        if retry_cited:
            fields, answer, cited = retry, retry_answer, retry_cited
    if not evidence and not answer.lstrip().lower().startswith("unverified"):
        answer = f"UNVERIFIED (not confirmed by the local corpus): {answer}"
    fields["answer"] = answer
    fields["follow_up_questions"] = [str(q) for q in (fields.get("follow_up_questions") or []) if str(q).strip()][:3]
    fields["evidence_status"] = _evidence_status(tasks)
    fields["standing_disclaimer"] = i18n.disclaimer(language)
    return fields, _extract_citations(evidence, jurisdiction, cited)


def live_registry_search(state: AgentState) -> dict[str, Any]:
    trace = state.get("execution_trace", [])
    trace.append("[CONNECTOR] Live web search for corpus gaps initiated")

    query = state["raw_query"]

    connector = LiveRegistryConnector()
    result = connector.search_registry(query)

    evidence = result.get("evidence", [])
    status = result.get("status", "error")

    if status == "phase2_not_enabled":
        trace.append(
            "[CONNECTOR] Phase 2 — live registry search not yet enabled "
            "(IP India / WIPO structured API wired in Phase 2)"
        )
    elif evidence:
        trace.append(f"[CONNECTOR] {len(evidence)} records returned ({status})")
        trace.append(f"[CONNECTOR] {len(evidence)} web results returned ({status})")
    else:
        trace.append(f"[CONNECTOR] No records returned ({status})")

    previous_status = state.get("overall_status")
    overall_status = "UNVERIFIED" if previous_status == "ABSTAIN" else previous_status
    trace.append(
        "[CONNECTOR] Corpus gaps will be answered with an UNVERIFIED label."
        if overall_status == "UNVERIFIED"
        else "[CONNECTOR] Web evidence will be used only to address corpus gaps and labeled UNVERIFIED."
    )

    return {
        "live_evidence": evidence,
        "connector_used": True,
        "connector_status": status,
        "execution_trace": trace,
        "overall_status": overall_status,
        "abstain": False,  # Clear abstain so main.py doesn't suppress the answer
        "abstain_reason": None,
    }


def generate(state: AgentState) -> dict[str, Any]:
    """
    Run Groq generation for each active jurisdiction in isolation.

    For 'both' mode: two sequential calls, each seeing ONLY its jurisdiction's
    chunks. Results are stored in separate state fields (national_answer /
    international_answer) — they are NEVER merged in this node.
    """

    query = state["raw_query"]
    category = state.get("formulation_category") or "unknown"
    mode = state["jurisdiction_mode"]
    calls = state.get("llm_calls_made", 0)

    nat_answer: Optional[dict] = None
    int_answer: Optional[dict] = None
    nat_citations: list[dict] = []
    int_citations: list[dict] = []
    live_ev = state.get("live_evidence", [])

    trace = state.get("execution_trace", [])
    trace.append("[GENERATOR] Response synthesis started")
    
    language = state.get("language", "en")
    validation_feedback = state.get("validation_feedback")

    # Issue 10: Strict isolation of context by jurisdiction.
    
    all_tasks = state.get("task_results", [])
    
    nat_tasks = [
        t for t in all_tasks
        # jurisdiction lives inside t["task"], not at top level of the task_result dict
        if (t.get("jurisdiction") or t.get("task", {}).get("jurisdiction", "")).lower() == "national"
    ]
    
    int_tasks = [
        t for t in all_tasks
        if (t.get("jurisdiction") or t.get("task", {}).get("jurisdiction", "")).lower() == "international"
    ]

    import concurrent.futures

    def run_nat():
        return _call_groq(
            query, category, "national", nat_tasks,
            live_evidence=live_ev,
            language=language,
            validation_feedback=validation_feedback,
        )

    def run_int():
        return _call_groq(
            query, category, "international", int_tasks,
            live_evidence=live_ev,
            language=language,
            validation_feedback=validation_feedback,
        )

    language_config = _output_language(language)
    _GENERATION_FALLBACK = {
        "answer": language_config["generation_error"],
        "follow_up_questions": [],
        "standing_disclaimer": language_config["disclaimer"],
    }

    if mode == "both":
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future_nat = executor.submit(run_nat)
            future_int = executor.submit(run_int)
            
            try:
                nat_answer, nat_citations = future_nat.result()
            except Exception as e:
                trace.append(f"[GENERATOR] National generation failed: {str(e)}")
                nat_answer = dict(_GENERATION_FALLBACK)
                nat_citations = []

            try:
                int_answer, int_citations = future_int.result()
            except Exception as e:
                trace.append(f"[GENERATOR] International generation failed: {str(e)}")
                int_answer = dict(_GENERATION_FALLBACK)
                int_citations = []
                
            calls += 2
    elif mode == "national":
        try:
            nat_answer, nat_citations = run_nat()
        except Exception as e:
            trace.append(f"[GENERATOR] National generation failed: {str(e)}")
            nat_answer = dict(_GENERATION_FALLBACK)
            nat_citations = []
        calls += 1
    elif mode == "international":
        try:
            int_answer, int_citations = run_int()
        except Exception as e:
            trace.append(f"[GENERATOR] International generation failed: {str(e)}")
            int_answer = dict(_GENERATION_FALLBACK)
            int_citations = []
        calls += 1
        
    trace.append("[GENERATOR] Response synthesized")

    return {
        "national_answer": nat_answer,
        "international_answer": int_answer,
        "national_citations": nat_citations,
        "international_citations": int_citations,
        "llm_calls_made": calls,
        "execution_trace": trace,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4. score_confidence — 0 LLM calls, heuristic from state data
# ══════════════════════════════════════════════════════════════════════════════

def _fill_rate(answer: Optional[dict]) -> float:
    if not answer:
        return 0.0
    if "answer" in answer:
        ans = answer["answer"]
        return 1.0 if (len(ans) > 20 and not ans.lower().startswith("[parse error")) else 0.0
        
    filled = sum(
        1
        for k in DISCLOSURE_FIELD_KEYS
        if answer.get(k)
        and not answer[k].lower().startswith("not applicable")
        and not answer[k].lower().startswith("[parse error")
        and len(answer[k]) > 5
    )
    return round(filled / len(DISCLOSURE_FIELD_KEYS), 4)


def _deterministic_template_answer(tasks: list[dict], jurisdiction: str = "national") -> tuple[str, list[dict]]:
    """Chunk-grounded template answer used when LLM generation cannot pass validation.
    Produces no free-form claims — only quotes retrieved evidence, cited with the
    same [E#] tags as the citation list."""
    evidence = _collect_evidence(tasks)
    if not evidence:
        return ("The verified corpus does not contain sufficient evidence to answer this query.", [])
    lines = ["The relevant provisions retrieved from the corpus are:"]
    for i, ch in enumerate(evidence, 1):
        m = ch.get("metadata", {})
        text = re.sub(r"\s+", " ", _strip_header(ch.get("content", ""))).strip()
        snippet = ". ".join(text.split(". ")[:2]).strip()[:400]
        lines.append(f"- **{m.get('act_name', 'Unknown Act')}**, {m.get('section_or_article', '')}: “{snippet}” [E{i}]")
    lines.append("\n_This answer quotes the sources directly because automated synthesis failed validation. Verify against the cited primary sources._")
    return ("\n".join(lines), _extract_citations(evidence, jurisdiction, set(range(1, len(evidence) + 1))))


def validate_response(state: AgentState) -> dict[str, Any]:
    trace = state.get("execution_trace", [])
    category = state.get("formulation_category", "unknown")
    failures = state.get("validation_failures", 0)
    
    # If it's not a formulation, skip validation
    if category in ("informational", "unknown"):
        return {"validation_failures": failures, "validation_feedback": None}



    if failures >= 2:
        trace.append("[VALIDATOR] Max validation failures — switching to deterministic template answer.")
        tasks = state.get("task_results") or []
        update = {}
        for j in ("national", "international"):
            if state.get(f"{j}_answer"):
                j_tasks = [t for t in tasks if (t.get("jurisdiction") or "").lower() == j]
                ans, cites = _deterministic_template_answer(j_tasks, j)
                update[f"{j}_answer"] = {"answer": ans, "follow_up_questions": [], "evidence_status": _evidence_status(j_tasks)}
                update[f"{j}_citations"] = cites
        return {
            **update,
            "validation_failures": failures,
            "validation_feedback": None,
            "overall_status": "PARTIAL",
            "confidence_band": "LOW",
            "abstain": False,
            "abstain_reason": None,
            "used_deterministic_fallback": True,
            "execution_trace": trace,  # Fix 4: was missing in original
        }

    gov_map_path = os.path.join(os.path.dirname(__file__), "..", "governed_by_map.json")
    allowed_acts = []
    if os.path.exists(gov_map_path):
        with open(gov_map_path, "r", encoding="utf-8") as f:
            gov_map = json.load(f)
            allowed_acts = gov_map.get(category, [])

    # Layer 1: Deterministic Allowlist
    illegal_citations = []
    citations = state.get("national_citations", []) + state.get("international_citations", [])
    for citation in citations:
        if not citation.get("cited", True):
            continue  # retrieved but not used in the answer
        act_id = citation.get("act_id")
        # Treat missing act_id as allowed to prevent false positives on badly metadata'd chunks, 
        # or we strictly reject. Let's be strict if act_id exists and is not allowed.
        if act_id and allowed_acts and act_id not in allowed_acts:
            illegal_citations.append(f"{citation.get('act_name')} ({act_id})")

    if illegal_citations:
        illegal_str = ", ".join(set(illegal_citations))
        trace.append(f"[VALIDATOR] Layer 1 failed: Illegal citations found for {category}: {illegal_str}")
        return {
            "validation_failures": failures + 1,
            "validation_feedback": f"Your response cited acts ({illegal_str}) that do not govern the '{category}' category. The allowed acts are: {', '.join(allowed_acts)}. Please rewrite the response using ONLY the allowed acts.",
            "execution_trace": trace
        }

    trace.append("[VALIDATOR] Layer 1 (Deterministic Allowlist) passed.")

    # Layer 2: LLM Consistency Check — skip on VERIFIED to save 1-2 Groq calls
    # (Layer 1 already confirmed no illegal citations; semantic re-check is only
    # worth the cost when evidence coverage is partial/uncertain).
    overall_status = state.get("overall_status", "")
    if overall_status == "VERIFIED":
        trace.append("[VALIDATOR] Layer 2 skipped — status already VERIFIED by generator.")
        return {"validation_feedback": None, "execution_trace": trace}
    if overall_status == "UNVERIFIED":
        trace.append("[VALIDATOR] Layer 2 skipped — no corpus evidence is available to verify this answer.")
        return {"validation_feedback": None, "execution_trace": trace}

    # Layer 2: LLM Consistency Check (Fix 5: use call_json_with_fallback, not raw llm.invoke)
    query = state["raw_query"]

    val_schema = '{"is_accurate": true, "reason": "<explanation>"}'
    val_sys_prefix = (
        "You are a strict legal reviewer. Verify if the response is fully supported by the "
        "retrieved evidence. Extract atomic claims from the response and check each one "
        "against the evidence. If any claim is unsupported, hallucinated, or contradicts "
        "the evidence, return is_accurate=false with a specific reason. "
        f"Return JSON: {val_schema}"
    )

    # Check national answer
    nat_answer = state.get("national_answer")
    if nat_answer:
        nat_context = _build_context(
            [t for t in state.get("task_results", [])
             if (t.get("jurisdiction") or t.get("task", {}).get("jurisdiction", "")).lower() == "national"],
            state.get("live_evidence", [])
        )
        nat_prompt = (f"{val_sys_prefix}\n\nQuery: {query}\n\n"
                      f"Evidence:\n{nat_context}\n\n"
                      f"Response to evaluate:\n{json.dumps(nat_answer, indent=2)}")
        parsed, val_provider = call_json_with_fallback(
            prompt=nat_prompt,
            schema=val_schema,
            trace=trace,
            context="VALIDATE_NAT",
        )
        if isinstance(parsed, dict) and not parsed.get("is_accurate", True):
            trace.append(f"[VALIDATOR] Layer 2 (Semantic) failed for national via {val_provider}: {parsed.get('reason')}")
            return {
                "validation_failures": failures + 1,
                "validation_feedback": (
                    f"Your national response was flagged as inaccurate. "
                    f"Reason: {parsed.get('reason')}. "
                    "Please remove or qualify the unsupported claim and answer with ONLY the supported claims. "
                    "Do not refuse to answer the entire query."
                ),
                "execution_trace": trace,
            }

    # Check international answer
    int_answer = state.get("international_answer")
    if int_answer:
        int_context = _build_context(
            [t for t in state.get("task_results", [])
             if (t.get("jurisdiction") or t.get("task", {}).get("jurisdiction", "")).lower() == "international"],
            state.get("live_evidence", [])
        )
        int_prompt = (f"{val_sys_prefix}\n\nQuery: {query}\n\n"
                      f"Evidence:\n{int_context}\n\n"
                      f"Response to evaluate:\n{json.dumps(int_answer, indent=2)}")
        parsed, val_provider = call_json_with_fallback(
            prompt=int_prompt,
            schema=val_schema,
            trace=trace,
            context="VALIDATE_INT",
        )
        if isinstance(parsed, dict) and not parsed.get("is_accurate", True):
            trace.append(f"[VALIDATOR] Layer 2 (Semantic) failed for international via {val_provider}: {parsed.get('reason')}")
            return {
                "validation_failures": failures + 1,
                "validation_feedback": (
                    f"Your international response was flagged as inaccurate. "
                    f"Reason: {parsed.get('reason')}. "
                    "Please remove or qualify the unsupported claim and answer with ONLY the supported claims. "
                    "Do not refuse to answer the entire query."
                ),
                "execution_trace": trace,
            }
            
    trace.append("[VALIDATOR] Layer 2 (Semantic Consistency) passed.")
    
    return {
        "validation_feedback": None,
        "execution_trace": trace
    }

def score_confidence(state: AgentState) -> dict[str, Any]:
    """
    Heuristic confidence score from retrieval signals already in state.

    Deliberately NOT a second LLM call. Logged as components so thresholds
    can be tuned empirically. NEVER returned to the frontend.

    Components:
      max_similarity         — strength of the best match
      mean_similarity        — overall retrieval quality
      relevant_chunk_count   — chunks above the threshold
      disclosure_fill_rate   — fraction of the 6 fields with substantive content

    Composite:  0.5 × max_sim + 0.3 × mean_sim + 0.2 × fill_rate
    (weights are a starting point, not a calibrated probability)
    """
    nat = state.get("retrieved_chunks_national") or []
    intl = state.get("retrieved_chunks_international") or []
    all_chunks = nat + intl

    if not all_chunks:
        return {"confidence_components": {}, "confidence_score": 0.0}

    sims = [c.get("similarity") for c in all_chunks if c.get("similarity") is not None]
    max_sim = round(max(sims), 4) if sims else 0.0
    mean_sim = round(sum(sims) / len(sims), 4) if sims else 0.0
    relevant_count = sum(1 for s in sims if s >= SIMILARITY_THRESHOLD)

    mode = state["jurisdiction_mode"]
    if mode == "both":
        fill = round(
            (_fill_rate(state.get("national_answer")) +
             _fill_rate(state.get("international_answer"))) / 2,
            4,
        )
    elif mode == "national":
        fill = _fill_rate(state.get("national_answer"))
    else:
        fill = _fill_rate(state.get("international_answer"))

    score = round(0.5 * max_sim + 0.3 * mean_sim + 0.2 * fill, 4)

    # Fix 1: Apply deterministic evidence-gate override.
    # The raw similarity score can be high even when most tasks failed retrieval
    # (e.g. one very similar chunk against 5 misses → 84% raw score, 3/6 sufficient).
    # This override ensures band reflects the gate verdict, not just embedding distances.
    overall_status = state.get("overall_status", "VERIFIED")
    task_results = state.get("task_results", [])
    sufficient_count = sum(1 for t in task_results if t.get("sufficient", False))
    total_tasks = len(task_results)
    sufficiency_ratio = sufficient_count / total_tasks if total_tasks > 0 else 0.0

    if overall_status == "ABSTAIN":
        # Gate said nothing was useful — force LOW regardless of embeddings
        band = "LOW"
        score = min(score, 0.35)
    elif overall_status == "PARTIAL":
        if sufficiency_ratio < 0.5:
            # Fewer than half the tasks came back — force LOW
            band = "LOW"
            score = min(score, 0.35)
        else:
            # At least half sufficient — cap at MEDIUM
            band = "MEDIUM"
            score = min(score, 0.65)
    else:
        # VERIFIED — normal band from raw score
        if score >= 0.7:
            band = "HIGH"
        elif score >= 0.4:
            band = "MEDIUM"
        else:
            band = "LOW"

    components = {
        "max_similarity": max_sim,
        "mean_similarity": mean_sim,
        "relevant_chunk_count": relevant_count,
        "disclosure_fill_rate": fill,
    }

    return {"confidence_components": components, "confidence_score": score, "confidence_band": band}


# ══════════════════════════════════════════════════════════════════════════════
# 5. log_and_serve — 0 LLM calls
# ══════════════════════════════════════════════════════════════════════════════

def log_and_serve(state: AgentState) -> dict[str, Any]:
    """
    Compute final latency, persist to SQLite query log, return latency update.
    The API response is built in main.py from the final state — confidence_score
    and all internal fields are stripped there before being sent to the frontend.
    """
    from services.query_log import log_query

    start = state.get("start_time")
    latency = round((time.time() - start) * 1000, 1) if start else None

    final_state = {**state, "latency_ms": latency}
    
    # Extract extended logging fields
    session_id = final_state.get("session_id", "unknown")
    raw_query = final_state.get("raw_query", "")
    jurisdiction_mode = final_state.get("jurisdiction_mode", "")
    formulation_category = final_state.get("formulation_category", "")
    confidence_score = final_state.get("confidence_score", 0.0)
    confidence_band = final_state.get("confidence_band", "LOW")
    llm_calls_made = final_state.get("llm_calls_made", 0)
    latency_ms = final_state.get("latency_ms", 0.0)
    
    log_query({
        "session_id": session_id,
        "user_id": final_state.get("user_id"),
        "raw_query": raw_query,
        "language": final_state.get("language"),
        "jurisdiction_mode": jurisdiction_mode,
        "formulation_category": formulation_category,
        "confidence_score": confidence_score,
        "confidence_band": confidence_band,
        "llm_calls_made": llm_calls_made,
        "latency_ms": latency_ms,
        "retrieved_chunks_national": final_state.get("retrieved_chunks_national", []),
        "retrieved_chunks_international": final_state.get("retrieved_chunks_international", []),
        "clarification_history": final_state.get("clarification_history", []),
        "national_citations": final_state.get("national_citations", []),
        "international_citations": final_state.get("international_citations", []),
        "abstain": final_state.get("abstain", False),
        "abstain_reason": final_state.get("abstain_reason"),
        "task_results": final_state.get("task_results", []),
        "confidence_components": final_state.get("confidence_components", {}),
        "full_state": final_state
    })

    return {"latency_ms": latency}
