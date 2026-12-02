"""
Intent classification: a small TF-IDF + logistic-regression model trained at
start-up on example phrases (no download needed), combined with a few
high-precision rules. Returns the intent and a confidence value.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .nlp_processor import NLPProcessor, get_processor

TRAINING_DATA: dict[str, list[str]] = {
    "greeting": ["hi", "hello", "hey there", "good morning", "good evening", "namaste", "hello medibot", "hi how are you", "yo"],
    "goodbye": ["bye", "goodbye", "see you", "that's all", "exit", "see you later", "good night"],
    "thanks": ["thank you", "thanks", "thanks a lot", "that helped", "appreciate it", "great thanks", "thank you so much"],
    "symptom_check": [
        "i have a fever and headache", "my throat hurts and i am coughing", "i feel dizzy and tired",
        "i've been vomiting since morning", "what could cause stomach pain and nausea", "i have a runny nose and sneezing",
        "check my symptoms", "i am feeling sick with body aches", "my head hurts and light bothers my eyes",
        "i have diarrhea and cramps", "what does it mean if i'm always thirsty and peeing a lot", "i have a rash and itching",
        "i keep wheezing at night", "i'm feeling feverish with chills", "burning when i pee", "symptom checker",
        "what might be causing my cough", "i have been feeling very tired and pale", "i also have a sore throat",
    ],
    "condition_info": [
        "what is diabetes", "tell me about asthma", "explain hypertension", "what causes migraine",
        "how is anemia treated", "what are the symptoms of flu", "information about gastritis",
        "what are the risk factors for high blood pressure", "how do i know if i have dehydration",
        "is the common cold contagious", "what is a uti", "how long does strep throat last", "what triggers allergies",
        "how can i prevent diabetes", "what is the difference between cold and flu", "how do you get stomach flu",
    ],
    "medication_info": [
        "what is paracetamol used for", "side effects of ibuprofen", "can i take aspirin", "tell me about cetirizine",
        "is metformin safe", "what does omeprazole do", "how does an inhaler work", "information about amoxicillin",
        "what is ors", "which medicine is for allergies", "what are antacids", "medicine for fever", "dose of paracetamol",
        "how many tablets can i take", "should i stop taking my medication", "drug interactions",
    ],
    "first_aid": [
        "how to treat a burn", "first aid for a cut", "what to do if someone is choking", "how to stop a nosebleed",
        "someone fainted what do i do", "how to do cpr", "first aid for sprained ankle", "bee sting what to do",
        "how to help someone having a seizure", "first aid for heat exhaustion", "first aid guide", "basic first aid",
    ],
    "terminology": [
        "what does chronic mean", "define tachycardia", "meaning of benign", "what is the medical term for fainting",
        "what does acute mean", "explain the word edema", "what is bmi", "what does malignant mean", "define prognosis",
    ],
    "prevention_lifestyle": [
        "how can i stay healthy", "tips for a healthy diet", "how much exercise do i need", "how much sleep do i need",
        "how much water should i drink", "how to boost immunity", "healthy lifestyle tips", "what should i eat to stay healthy",
        "how to prevent infections", "give me a health tip", "nutrition advice", "how to lose weight safely",
        "when should i get a flu shot", "how long to wash hands", "normal blood pressure",
    ],
    "emergency_help": ["emergency", "emergency number", "i need an ambulance", "call ambulance", "help emergency", "what is the emergency number in india"],
    "bot_info": ["who are you", "what can you do", "are you a doctor", "how do you work", "what is medibot", "help"],
}

_RULES: list[tuple[str, re.Pattern]] = [
    ("thanks", re.compile(r"^(thanks?|thank you|thx|ty)\b")),
    ("greeting", re.compile(r"^(hi|hello|hey|namaste|good (morning|afternoon|evening))\b[\s!.]*$")),
    ("goodbye", re.compile(r"^(bye|goodbye|good night|see you)\b")),
    ("first_aid", re.compile(r"\bfirst aid\b|\bcpr\b|what (do i|should i|to) do if (someone|somebody|a person|my)")),
    ("terminology", re.compile(r"\b(define|definition of|meaning of|medical term|what does (the word )?\w+ mean)\b")),
    ("emergency_help", re.compile(r"\b(ambulance|emergency number|emergency contact)\b")),
    ("medication_info", re.compile(r"\b(dose|dosage|how many (tablets|pills|mg)|mg of|side effects?|stop taking|prescribe|prescription)\b")),
]


@dataclass
class IntentResult:
    intent: str
    confidence: float
    source: str  # "rule" | "model"


class IntentClassifier:
    def __init__(self, nlp: NLPProcessor | None = None) -> None:
        self.nlp = nlp or get_processor()
        texts, labels = [], []
        for intent, examples in TRAINING_DATA.items():
            for ex in examples:
                texts.append(self.nlp.normalize(ex))
                labels.append(intent)
        features = FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)),
        ])
        self.model = Pipeline([("features", features),
                               ("clf", LogisticRegression(max_iter=2000, C=8.0, class_weight="balanced"))])
        self.model.fit(texts, labels)

    def classify(self, text: str) -> IntentResult:
        norm = self.nlp.normalize(text)
        if not norm:
            return IntentResult("unknown", 0.0, "rule")
        for intent, pattern in _RULES:
            if pattern.search(norm):
                return IntentResult(intent, 1.0, "rule")
        probs = self.model.predict_proba([norm])[0]
        best = int(probs.argmax())
        return IntentResult(self.model.classes_[best], float(probs[best]), "model")
