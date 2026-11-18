/* =========================================================
   LANGUAGE CONFIGURATION
   ========================================================= */

export const LANGUAGES = {
  English: { code: "en-IN", label: "English" },
  Hindi:   { code: "hi-IN", label: "हिन्दी" },
  Sanskrit:{ code: "sa-IN", label: "संस्कृतम्" },
  Bengali: { code: "bn-IN", label: "বাংলা" },
  Tamil:   { code: "ta-IN", label: "தமிழ்" },
  Telugu:  { code: "te-IN", label: "తెలుగు" },
};


/* =========================================================
   TRANSLATIONS
   ========================================================= */

const translations = {

  /* ---------- WIZARD ---------- */

  "welcome_1": {
    English:  "Namaste. Before I begin the legal research, I need to understand the nature of your formulation.",
    Hindi:    "नमस्ते। कानूनी अनुसंधान शुरू करने से पहले, मुझे आपके सूत्र की प्रकृति को समझना होगा।",
    Sanskrit: "नमस्ते। विधिक अनुसन्धानम् आरभ्यमाणम् पूर्वम्, मह्यम् भवतः सूत्रस्य स्वरूपं ज्ञातुं आवश्यकम्।",
    Bengali:  "নমস্কার। আইনি গবেষণা শুরু করার আগে, আমাকে আপনার সূত্রের প্রকৃতি বুঝতে হবে।",
    Tamil:   "வணக்கம். சட்ட ஆராய்ச்சியைத் தொடங்குவதற்கு முன், உங்கள் சூத்திரத்தின் தன்மையை நான் புரிந்துகொள்ள வேண்டும்.",
    Telugu:  "నమస్కారం. చట్టపరమైన పరిశోధన ప్రారంభించే ముందు, మీ సూత్రం యొక్క స్వభావాన్ని నేను అర్థం చేసుకోవాలి.",
  },

  "welcome_2": {
    English:  "I will first ask a short classification sequence, followed by a few formulation-specific questions. Your answers will be used to structure the legal research.",
    Hindi:    "मैं पहले एक छोटा वर्गीकरण क्रम पूछूँगा, उसके बाद कुछ सूत्र-विशिष्ट प्रश्न। आपके उत्तरों का उपयोग कानूनी अनुसंधान को संरचित करने के लिए किया जाएगा।",
    Sanskrit: "प्रथमम् संक्षिप्तं वर्गीकरण क्रमं प्रश्नास्मि, ततः केचन सूत्र-विशिष्ट प्रश्नाः। भवतः उत्तराणां उपयोगेन विधिक अनुसन्धानं व्यवस्थितं भविष्यति।",
    Bengali:  "আমি প্রথমে একটি সংক্ষিপ্ত শ্রেণিবিন্যাস ধারা জিজ্ঞাসা করব, তারপর কয়েকটি সূত্র-নির্দিষ্ট প্রশ্ন। আপনার উত্তরগুলি আইনি গবেষণা গঠনে ব্যবহৃত হবে।",
    Tamil:   "முதலில் ஒரு குறுகிய வகைப்பாட்டு வரிசையைக் கேட்பேன், அதன் பின் சில சூத்திர-குறிப்பிட்ட கேள்விகள். உங்கள் பதில்கள் சட்ட ஆராய்ச்சியை வடிவமைக்க பயன்படுத்தப்படும்.",
    Telugu:  "ముందుగా నేను ఒక సంక్షిప్త వర్గీకరణ క్రమాన్ని అడుగుతాను, ఆ తర్వాత కొన్ని సూత్ర-నిర్దిష్ట ప్రశ్నలు. మీ సమాధానాలు చట్టపరమైన పరిశోధనను రూపొందించడానికి ఉపయోగించబడతాయి.",
  },

  "welcome_question": {
    English:  "What kind of formulation are you looking to assess?",
    Hindi:    "आप किस प्रकार के सूत्र (फॉर्मूलेशन) का मूल्यांकन करना चाहते हैं?",
    Sanskrit: "भवान् कीदृशस्य सूत्रस्य मूल्यांकनं कर्तुम् इच्छति?",
    Bengali:  "আপনি কোন ধরণের সূত্রের মূল্যায়ন করতে চাইছেন?",
    Tamil:   "நீங்கள் எவ்வகை சூத்திரத்தை மதிப்பிட விரும்புகிறீர்கள்?",
    Telugu:  "మీరు ఏ రకమైన సూత్రాన్ని అంచనా వేయాలనుకుంటున్నారు?",
  },

  "continue_followup": {
    English:  "Let's continue with a few formulation-specific questions.",
    Hindi:    "आइए कुछ सूत्र-विशिष्ट प्रश्नों के साथ जारी रखें।",
    Sanskrit: "आवश्यकानां सूत्र-विशिष्ट प्रश्नानां सह अग्रे गच्छाम।",
    Bengali:  "আসুন কয়েকটি সূত্র-নির্দিষ্ট প্রশ্নের সাথে এগিয়ে যাই।",
    Tamil:   "சில சூத்திர-குறிப்பிட்ட கேள்விகளுடன் தொடர்வோம்.",
    Telugu:  "కొన్ని సూత్ర-నిర్దిష్ట ప్రశ్నలతో ముందుకు సాగదాం.",
  },

  "classification_result": {
    English:  "Based on the answers provided, the formulation is preliminarily classified as {result}.",
    Hindi:    "दिए गए उत्तरों के आधार पर, सूत्र को प्रारंभिक रूप से {result} के रूप में वर्गीकृत किया गया है।",
    Sanskrit: "दत्तेषु उत्तरेषु आधारेण, सूत्रस्य प्रारंभिकवर्गीकरणं {result} इति भवति।",
    Bengali:  "প্রদত্ত উত্তরের ভিত্তিতে, সূত্রটিকে প্রাথমিকভাবে {result} হিসাবে শ্রেণিবদ্ধ করা হয়েছে।",
    Tamil:   "வழங்கப்பட்ட பதில்களின் அடிப்படையில், சூத்திரம் முதல்நிலையாக {result} என வகைப்படுத்தப்பட்டுள்ளது.",
    Telugu:  "అందించిన సమాధానాల ఆధారంగా, సూత్రం ప్రాథమికంగా {result} గా వర్గీకరించబడింది.",
  },

  "classification_additional": {
    English:  "I need a few additional details before preparing the legal research.",
    Hindi:    "कानूनी अनुसंधान तैयार करने से पहले मुझे कुछ अतिरिक्त जानकारी चाहिए।",
    Sanskrit: "विधिक अनुसन्धानं तयारं कर्तुं पूर्वम् अहम् केचन अतिरिक्तविवरणानि इच्छामि।",
    Bengali:  "আইনি গবেষণা প্রস্তুত করার আগে আমার কিছু অতিরিক্ত তথ্য প্রয়োজন।",
    Tamil:   "சட்ட ஆராய்ச்சியைத் தயாரிப்பதற்கு முன் எனக்கு சில கூடுதல் விவரங்கள் வேண்டும்.",
    Telugu:  "చట్టపరమైన పరిశోధనను సిద్ధం చేసే ముందు నాకు కొన్ని అదనపు వివరాలు అవసరం.",
  },

  "thank_ready": {
    English:  "Thank you. I now have the formulation details required to structure the legal research.",
    Hindi:    "धन्यवाद। मेरे पास अब कानूनी अनुसंधान की संरचना के लिए आवश्यक सूत्र विवरण हैं।",
    Sanskrit: "धन्यवादः। विधिक अनुसन्धानस्य व्यवस्थापनाय आवश्यकाः सूत्रविवरणाः अद्य मम सन्ति।",
    Bengali:  "ধন্যবাদ। এখন আমার কাছে আইনি গবেষণা গঠনের জন্য প্রয়োজনীয় সূত্র বিবরণ রয়েছে।",
    Tamil:   "நன்றி. சட்ட ஆராய்ச்சியை வடிவமைக்கத் தேவையான சூத்திர விவரங்கள் இப்போது என்னிடம் உள்ளன.",
    Telugu:  "ధన్యవాదాలు. చట్టపరమైన పరిశోధనను రూపొందించడానికి అవసరమైన సూత్ర వివరాలు ఇప్పుడు నా వద్ద ఉన్నాయి.",
  },

  "I_need_more": {
    English:  "I need a few additional details before preparing the legal research.",
    Hindi:    "कानूनी अनुसंधान तैयार करने से पहले मुझे कुछ अतिरिक्त जानकारी चाहिए।",
    Sanskrit: "विधिक अनुसन्धानं तयारं कर्तुं पूर्वम् केचन अतिरिक्तविवरणानि आवश्यकानि।",
    Bengali:  "আইনি গবেষণা প্রস্তুত করার আগে আমার কিছু অতিরিক্ত তথ্য প্রয়োজন।",
    Tamil:   "சட்ட ஆராய்ச்சியைத் தயாரிப்பதற்கு முன் சில கூடுதல் விவரங்கள் வேண்டும்.",
    Telugu:  "చట్టపరమైన పరిశోధనను సిద్ధం చేసే ముందు కొన్ని అదనపు వివరాలు అవసరం.",
  },

  /* ---------- RESEARCH CARD ---------- */

  "research_summary": {
    English:  "Research summary",
    Hindi:    "अनुसंधान सारांश",
    Sanskrit: "अनुसन्धान सारांशः",
    Bengali:  "গবেষণা সারসংক্ষেপ",
    Tamil:   "ஆராய்ச்சி சுருக்கம்",
    Telugu:  "పరిశోధన సారాంశం",
  },

  "key_considerations": {
    English:  "Key considerations",
    Hindi:    "प्रमुख विचार",
    Sanskrit: "प्रधानाः विचाराः",
    Bengali:  "মূল বিবেচনা",
    Tamil:   "முக்கிய கருத்துகள்",
    Telugu:  "ముఖ్యమైన ఆలోచనలు",
  },

  "official_references": {
    English:  "Official references",
    Hindi:    "आधिकारिक संदर्भ",
    Sanskrit: "आधिकारिक सन्दर्भाः",
    Bengali:  "অফিসিয়াল রেফারেন্স",
    Tamil:   "அதிகாரப்பூர்வ குறிப்புகள்",
    Telugu:  "అధికారిక సూచనలు",
  },

  /* ---------- DISCLAIMER ---------- */

  "info_not_legal": {
    English:  "Information, not legal advice.",
    Hindi:    "जानकारी, कानूनी सलाह नहीं।",
    Sanskrit: "सूचना, न तु विधिपरामर्शः।",
    Bengali:  "তথ্য, আইনি পরামর্শ নয়।",
    Tamil:   "தகவல், சட்ட ஆலோசனை அல்ல.",
    Telugu:  "సమాచారం, చట్టపరమైన సలహా కాదు.",
  },

  "disclaimer_main": {
    English:  "IP-SHAKTI SAHAYAK provides legal research and information for reference purposes. Always verify the current law and official sources before relying on any information.",
    Hindi:    "IP-SHAKTI SAHAYAK संदर्भ उद्देश्यों के लिए कानूनी अनुसंधान और जानकारी प्रदान करता है। किसी भी जानकारी पर भरोसा करने से पहले हमेशा वर्तमान कानून और आधिकारिक स्रोतों की जाँच करें।",
    Sanskrit: "IP-SHAKTI SAHAYAK सन्दर्प्रयोजनार्थं विधिक अनुसन्धानं तथा सूचां प्रददाति। कस्यापि सूचनायाः अवलम्बनं पूर्वम् सदा वर्तमानविधिं आधिकारिकस्रोतांश्च परीक्ष्यताम्।",
    Bengali:  "IP-SHAKTI SAHAYAK রেফারেন্স উদ্দেশ্যে আইনি গবেষণা ও তথ্য প্রদান করে। যেকোনো তথ্যের ওপর নির্ভর করার আগে সর্বদা বর্তমান আইন ও অফিসিয়াল সোর্স যাচাই করুন।",
    Tamil:   "IP-SHAKTI SAHAYAK குறிப்பு நோக்கங்களுக்காக சட்ட ஆராய்ச்சி மற்றும் தகவலை வழங்குகிறது. எந்த தகவலையும் நம்புவதற்கு முன் எப்போதும் தற்போதைய சட்டம் மற்றும் அதிகாரப்பூர்வ ஆதாரங்களை சரிபார்க்கவும்.",
    Telugu:  "IP-SHAKTI SAHAYAK సూచన ప్రయోజనాల కోసం చట్టపరమైన పరిశోధన మరియు సమాచారాన్ని అందిస్తుంది. ఏదైనా సమాచారంపై ఆధారపడే ముందు ఎల్లప్పుడూ ప్రస్తుత చట్టం మరియు అధికారిక మూలాలను ధృవీకరించండి.",
  },

  "research_disclaimer_detail": {
    English:  "This result is intended for informational and research purposes only. Verify the applicable law and official source before relying on it.",
    Hindi:    "यह परिणाम केवल सूचना और अनुसंधान उद्देश्यों के लिए है। इस पर भरोसा करने से पहले लागू कानून और आधिकारिक स्रोत की जाँच करें।",
    Sanskrit: "इदं परिणामं केवलं सूचनायाः अनुसन्धानयोः प्रयोजनार्थम्। अस्य अवलम्बनं पूर्वम् प्रवर्तमानविधिं आधिकारिकस्रोतं च परीक्ष्यताम्।",
    Bengali:  "এই ফলাফল শুধুমাত্র তথ্য ও গবেষণার উদ্দেশ্যে প্রদান করা হয়েছে। এটির ওপর নির্ভর করার আগে প্রযোজ্য আইন ও অফিসিয়াল সোর্স যাচাই করুন।",
    Tamil:   "இந்த முடிவு தகவல் மற்றும் ஆராய்ச்சி நோக்கங்களுக்காக மட்டுமே உள்ளது. இதை நம்புவதற்கு முன் பொருந்தும் சட்டம் மற்றும் அதிகாரப்பூர்வ ஆதாரத்தை சரிபார்க்கவும்.",
    Telugu:  "ఈ ఫలితం సమాచార మరియు పరిశోధన ప్రయోజనాల కోసం మాత్రమే ఉద్దేశించబడింది. దీనిపై ఆధారపడే ముందు వర్తించే చట్టం మరియు అధికారిక మూలాన్ని ధృవీకరించండి.",
  },

  "verify": {
    English:  "Please verify the current position against the latest official source before relying on it.",
    Hindi:    "कृपया इस पर भरोसा करने से पहले नवीनतम आधिकारिक स्रोत के विरुद्ध वर्तमान स्थिति की जाँच करें।",
    Sanskrit: "कृपया अस्य अवलम्बनं पूर्वम् नवीनतमाधिकारिकस्रोतस्य सह वर्तमानस्थितिं परीक्ष्यताम्।",
    Bengali:  "অনুগ্রহ করে এটির ওপর নির্ভর করার আগে সর্বশেষ অফিসিয়াল সোর্সের সাথে বর্তমান অবস্থা যাচাই করুন।",
    Tamil:   "இதை நம்புவதற்கு முன் சமீபத்திய அதிகாரப்பூர்வ ஆதாரத்திற்கு எதிராக தற்போதைய நிலையை சரிபார்க்கவும்.",
    Telugu:  "దీనిపై ఆధారపడే ముందు తాజా అధికారిక మూలంతో ప్రస్తుత స్థితిని ధృవీకరించండి.",
  },

  /* ---------- RESEARCH CHAT ---------- */

  "chat_placeholder": {
    English:  "Ask about patentability, TKDL, ABS compliance, GI, or formulation classification…",
    Hindi:    "पेटेंट योग्यता, TKDL, ABS अनुपालन, GI या फॉर्मूलेशन वर्गीकरण के बारे में पूछें…",
    Sanskrit: "पेटेण्ट्-योग्यता, TKDL, ABS, GI, योगवर्गीकरणं वा विषये पृच्छतु…",
    Bengali:  "পেটেন্টযোগ্যতা, TKDL, ABS সম্মতি, GI বা ফর্মুলেশন শ্রেণিবিন্যাস সম্পর্কে জিজ্ঞাসা করুন…",
    Tamil:    "காப்புரிமைத் தகுதி, TKDL, ABS இணக்கம், GI அல்லது மருந்து வகைப்பாடு பற்றிக் கேளுங்கள்…",
    Telugu:   "పేటెంట్ అర్హత, TKDL, ABS అనుసరణ, GI లేదా సూత్రీకరణ వర్గీకరణ గురించి అడగండి…",
  },
  "chat_welcome": {
    English:  "Welcome to IP-SHAKTI Sahayak.\n\nAsk a question about patents, TKDL, biodiversity, GI, regulatory classification, treaties or formulation research.",
    Hindi:    "IP-SHAKTI सहायक में आपका स्वागत है।\n\nपेटेंट, TKDL, जैव विविधता, GI, नियामक वर्गीकरण, संधियों या फॉर्मूलेशन शोध के बारे में प्रश्न पूछें।",
    Sanskrit: "IP-SHAKTI सहायके स्वागतम्।\n\nपेटेण्ट्, TKDL, जैवविविधता, GI, नियामकवर्गीकरणं, सन्धयः योगानुसन्धानं वा विषये प्रश्नं पृच्छतु।",
    Bengali:  "IP-SHAKTI সহায়কে স্বাগতম।\n\nপেটেন্ট, TKDL, জীববৈচিত্র্য, GI, নিয়ন্ত্রক শ্রেণিবিন্যাস, চুক্তি বা ফর্মুলেশন গবেষণা নিয়ে প্রশ্ন করুন।",
    Tamil:    "IP-SHAKTI சகாயக்கிற்கு வரவேற்கிறோம்.\n\nகாப்புரிமை, TKDL, பல்லுயிர், GI, ஒழுங்குமுறை வகைப்பாடு, ஒப்பந்தங்கள் அல்லது மருந்து ஆராய்ச்சி பற்றிக் கேளுங்கள்.",
    Telugu:   "IP-SHAKTI సహాయక్‌కు స్వాగతం.\n\nపేటెంట్లు, TKDL, జీవవైవిధ్యం, GI, నియంత్రణ వర్గీకరణ, ఒప్పందాలు లేదా సూత్రీకరణ పరిశోధన గురించి అడగండి.",
  },
  "empty_heading": {
    English: "What's on your mind today?", Hindi: "आज आप क्या जानना चाहते हैं?", Sanskrit: "अद्य भवान् किं ज्ञातुम् इच्छति?",
    Bengali: "আজ আপনি কী জানতে চান?", Tamil: "இன்று நீங்கள் எதைப் பற்றி அறிய விரும்புகிறீர்கள்?", Telugu: "ఈ రోజు మీరు ఏమి తెలుసుకోవాలనుకుంటున్నారు?",
  },
  "status_ready": { English: "Ready", Hindi: "तैयार", Sanskrit: "सज्जम्", Bengali: "প্রস্তুত", Tamil: "தயார்", Telugu: "సిద్ధం" },
  "status_researching": { English: "Researching…", Hindi: "शोध जारी है…", Sanskrit: "अनुसन्धानं प्रचलति…", Bengali: "গবেষণা চলছে…", Tamil: "ஆராய்கிறது…", Telugu: "పరిశోధిస్తోంది…" },
  "status_waiting": { English: "Waiting for clarification", Hindi: "स्पष्टीकरण की प्रतीक्षा", Sanskrit: "स्पष्टीकरणस्य प्रतीक्षा", Bengali: "স্পষ্টীকরণের অপেক্ষা", Tamil: "தெளிவுபடுத்தலுக்காகக் காத்திருக்கிறது", Telugu: "స్పష్టీకరణ కోసం వేచి ఉంది" },
  "not_legal_advice": { English: "Information, not legal advice.", Hindi: "जानकारी, कानूनी सलाह नहीं।", Sanskrit: "सूचना, न तु विधिकपरामर्शः।", Bengali: "তথ্য, আইনি পরামর্শ নয়।", Tamil: "தகவல் மட்டுமே, சட்ட ஆலோசனை அல்ல.", Telugu: "సమాచారం మాత్రమే, న్యాయ సలహా కాదు." },
  "stage_1": { English: "Understanding your question…", Hindi: "आपका प्रश्न समझ रहे हैं…", Sanskrit: "प्रश्नं अवगच्छामि…", Bengali: "আপনার প্রশ্ন বুঝছি…", Tamil: "உங்கள் கேள்வியைப் புரிந்துகொள்கிறது…", Telugu: "మీ ప్రశ్నను అర్థం చేసుకుంటోంది…" },
  "stage_2": { English: "Planning research tasks…", Hindi: "शोध कार्य तय कर रहे हैं…", Sanskrit: "अनुसन्धानकार्याणि योजयामि…", Bengali: "গবেষণার কাজ পরিকল্পনা করছি…", Tamil: "ஆராய்ச்சிப் பணிகளைத் திட்டமிடுகிறது…", Telugu: "పరిశోధన పనులను ప్రణాళిక చేస్తోంది…" },
  "stage_3": { English: "Searching statutes, rules and treaties…", Hindi: "अधिनियम, नियम और संधियाँ खोज रहे हैं…", Sanskrit: "अधिनियमान् नियमान् सन्धीन् च अन्विष्यामि…", Bengali: "আইন, বিধি ও চুক্তি খুঁজছি…", Tamil: "சட்டங்கள், விதிகள், ஒப்பந்தங்களைத் தேடுகிறது…", Telugu: "చట్టాలు, నియమాలు, ఒప్పందాలను వెతుకుతోంది…" },
  "stage_4": { English: "Checking the evidence…", Hindi: "साक्ष्य जाँच रहे हैं…", Sanskrit: "प्रमाणानि परीक्षे…", Bengali: "প্রমাণ যাচাই করছি…", Tamil: "ஆதாரங்களைச் சரிபார்க்கிறது…", Telugu: "ఆధారాలను తనిఖీ చేస్తోంది…" },
  "stage_5": { English: "Drafting a cited answer…", Hindi: "संदर्भ सहित उत्तर तैयार कर रहे हैं…", Sanskrit: "सप्रमाणम् उत्तरं रचयामि…", Bengali: "সূত্রসহ উত্তর লিখছি…", Tamil: "மேற்கோள்களுடன் பதிலைத் தயாரிக்கிறது…", Telugu: "ఆధారాలతో సమాధానం రాస్తోంది…" },
  "badge_verified": { English: "Verified in corpus", Hindi: "स्रोतों से सत्यापित", Sanskrit: "स्रोतैः प्रमाणितम्", Bengali: "উৎস দ্বারা যাচাইকৃত", Tamil: "மூலங்களால் சரிபார்க்கப்பட்டது", Telugu: "మూలాల ద్వారా ధృవీకరించబడింది" },
  "badge_partial": { English: "Partly verified", Hindi: "आंशिक रूप से सत्यापित", Sanskrit: "अंशतः प्रमाणितम्", Bengali: "আংশিক যাচাইকৃত", Tamil: "பகுதியாகச் சரிபார்க்கப்பட்டது", Telugu: "పాక్షికంగా ధృవీకరించబడింది" },
  "badge_none": { English: "Not verified in corpus", Hindi: "स्रोतों से सत्यापित नहीं", Sanskrit: "स्रोतैः अप्रमाणितम्", Bengali: "উৎস দ্বারা যাচাই হয়নি", Tamil: "மூலங்களால் சரிபார்க்கப்படவில்லை", Telugu: "మూలాల ద్వారా ధృవీకరించబడలేదు" },
  "answer_national": { English: "National (India)", Hindi: "राष्ट्रीय (भारत)", Sanskrit: "राष्ट्रियम् (भारतम्)", Bengali: "জাতীয় (ভারত)", Tamil: "தேசிய (இந்தியா)", Telugu: "జాతీయ (భారత్)" },
  "answer_international": { English: "International", Hindi: "अंतरराष्ट्रीय", Sanskrit: "अन्ताराष्ट्रियम्", Bengali: "আন্তর্জাতিক", Tamil: "சர்வதேசம்", Telugu: "అంతర్జాతీయం" },
  "ask_next": { English: "ASK NEXT", Hindi: "आगे पूछें", Sanskrit: "अग्रे पृच्छतु", Bengali: "পরবর্তী প্রশ্ন", Tamil: "அடுத்து கேளுங்கள்", Telugu: "తర్వాత అడగండి" },
  "copy": { English: "Copy", Hindi: "कॉपी", Sanskrit: "प्रतिलिपिः", Bengali: "কপি", Tamil: "நகலெடு", Telugu: "కాపీ" },
  "copied": { English: "Copied", Hindi: "कॉपी हुआ", Sanskrit: "प्रतिलिपितम्", Bengali: "কপি হয়েছে", Tamil: "நகலெடுக்கப்பட்டது", Telugu: "కాపీ అయింది" },
  "listen": { English: "Listen", Hindi: "सुनें", Sanskrit: "शृणोतु", Bengali: "শুনুন", Tamil: "கேளுங்கள்", Telugu: "వినండి" },
  "stop": { English: "Stop", Hindi: "रोकें", Sanskrit: "विरमतु", Bengali: "থামান", Tamil: "நிறுத்து", Telugu: "ఆపండి" },
  "view_references": { English: "View {n} references", Hindi: "{n} संदर्भ देखें", Sanskrit: "{n} सन्दर्भान् पश्यतु", Bengali: "{n}টি সূত্র দেখুন", Tamil: "{n} மேற்கோள்களைப் பார்க்க", Telugu: "{n} ఆధారాలను చూడండి" },
  "clarification_needed": { English: "CLARIFICATION NEEDED", Hindi: "स्पष्टीकरण आवश्यक", Sanskrit: "स्पष्टीकरणम् आवश्यकम्", Bengali: "স্পষ্টীকরণ প্রয়োজন", Tamil: "தெளிவுபடுத்தல் தேவை", Telugu: "స్పష్టీకరణ అవసరం" },
  "yes": { English: "Yes", Hindi: "हाँ", Sanskrit: "आम्", Bengali: "হ্যাঁ", Tamil: "ஆம்", Telugu: "అవును" },
  "no": { English: "No", Hindi: "नहीं", Sanskrit: "न", Bengali: "না", Tamil: "இல்லை", Telugu: "కాదు" },
  "yes_hint": { English: "This applies", Hindi: "यह लागू होता है", Sanskrit: "एतत् प्रयुज्यते", Bengali: "এটি প্রযোজ্য", Tamil: "இது பொருந்தும்", Telugu: "ఇది వర్తిస్తుంది" },
  "no_hint": { English: "This does not apply", Hindi: "यह लागू नहीं होता", Sanskrit: "एतत् न प्रयुज्यते", Bengali: "এটি প্রযোজ্য নয়", Tamil: "இது பொருந்தாது", Telugu: "ఇది వర్తించదు" },
  "web_sources": { English: "Web sources used for gaps in the corpus (unverified)", Hindi: "कॉर्पस में कमी के लिए प्रयुक्त वेब स्रोत (असत्यापित)", Sanskrit: "स्रोतन्यूनतायै उपयुक्ताः जालस्रोताः (अप्रमाणिताः)", Bengali: "সংগ্রহে ঘাটতির জন্য ব্যবহৃত ওয়েব উৎস (অযাচাইকৃত)", Tamil: "தொகுப்பில் இல்லாதவற்றுக்குப் பயன்படுத்திய இணைய மூலங்கள் (சரிபார்க்கப்படாதவை)", Telugu: "సంగ్రహంలో లోటుకు ఉపయోగించిన వెబ్ మూలాలు (ధృవీకరించనివి)" },
  "new_research": { English: "New research", Hindi: "नया शोध", Sanskrit: "नूतनम् अनुसन्धानम्", Bengali: "নতুন গবেষণা", Tamil: "புதிய ஆராய்ச்சி", Telugu: "కొత్త పరిశోధన" },
};


/* =========================================================
   HELPER
   ========================================================= */

/**
 * Translate a key into the selected language.
 * Falls back to English if no translation exists.
 * Supports {placeholder} substitution.
 *
 * @param {string} key
 * @param {string} language
 * @param {Object} [vars]  — optional { placeholder: value } map
 * @returns {string}
 */
export function t(key, language, vars) {
  const entry = translations[key];

  if (!entry) {
    return key;
  }

  let text = entry[language] || entry.English || key;

  if (vars) {
    Object.entries(vars).forEach(([k, v]) => {
      text = text.replace(`{${k}}`, v);
    });
  }

  return text;
}
