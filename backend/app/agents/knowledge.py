"""Built-in clinical knowledge used by the offline rule engine.

This is a compact, curated starter knowledge base. It is NOT a substitute for a licensed
drug-interaction database or clinical guidelines; production deployments should plug in a
certified source (e.g. national drug registry / commercial interaction API) via the same interfaces.
"""
import re

# ------------------------------------------------------------------ ICD-10 (WHO) with EN + SR keywords
ICD10 = [
    ("I10", "Essential (primary) hypertension", ["hypertension", "high blood pressure", "hipertenzija", "povišen pritisak", "visok pritisak"]),
    ("E11.9", "Type 2 diabetes mellitus without complications", ["type 2 diabetes", "diabetes", "t2dm", "dijabetes", "šećerna bolest"]),
    ("E10.9", "Type 1 diabetes mellitus without complications", ["type 1 diabetes", "t1dm", "dijabetes tip 1"]),
    ("E78.5", "Hyperlipidaemia, unspecified", ["hyperlipidemia", "hyperlipidaemia", "high cholesterol", "dyslipidemia", "holesterol", "hiperlipidemija"]),
    ("E03.9", "Hypothyroidism, unspecified", ["hypothyroidism", "underactive thyroid", "hipotireoza"]),
    ("E05.9", "Thyrotoxicosis, unspecified", ["hyperthyroidism", "thyrotoxicosis", "hipertireoza"]),
    ("E66.9", "Obesity, unspecified", ["obesity", "obese", "gojaznost"]),
    ("D64.9", "Anaemia, unspecified", ["anemia", "anaemia", "anemija", "malokrvnost"]),
    ("D50.9", "Iron deficiency anaemia, unspecified", ["iron deficiency", "sideropenijska anemija", "nedostatak gvožđa"]),
    ("J06.9", "Acute upper respiratory infection, unspecified", ["upper respiratory infection", "common cold", "uri", "prehlada", "infekcija gornjih disajnih puteva"]),
    ("J02.9", "Acute pharyngitis, unspecified", ["pharyngitis", "sore throat", "faringitis", "grlobolja", "bol u grlu"]),
    ("J03.9", "Acute tonsillitis, unspecified", ["tonsillitis", "tonzilitis", "angina krajnika"]),
    ("J11.1", "Influenza with other respiratory manifestations, virus not identified", ["influenza", "flu", "grip"]),
    ("U07.1", "COVID-19, virus identified", ["covid", "covid-19", "sars-cov-2", "korona"]),
    ("J18.9", "Pneumonia, unspecified organism", ["pneumonia", "pneumonija", "upala pluća"]),
    ("J20.9", "Acute bronchitis, unspecified", ["bronchitis", "bronhitis"]),
    ("J45.9", "Asthma, unspecified", ["asthma", "astma"]),
    ("J44.9", "Chronic obstructive pulmonary disease, unspecified", ["copd", "chronic obstructive", "hobp", "hronična opstruktivna"]),
    ("I20.9", "Angina pectoris, unspecified", ["angina", "angina pectoris", "stenokardija"]),
    ("I21.9", "Acute myocardial infarction, unspecified", ["myocardial infarction", "heart attack", "stemi", "nstemi", "infarkt"]),
    ("I48.9", "Atrial fibrillation and atrial flutter, unspecified", ["atrial fibrillation", "afib", "a-fib", "atrijalna fibrilacija", "treperenje pretkomora"]),
    ("I50.9", "Heart failure, unspecified", ["heart failure", "cardiac failure", "srčana insuficijencija", "slabost srca"]),
    ("I63.9", "Cerebral infarction, unspecified", ["stroke", "cerebral infarction", "moždani udar", "šlog"]),
    ("G43.9", "Migraine, unspecified", ["migraine", "migrena"]),
    ("G44.2", "Tension-type headache", ["tension headache", "tenziona glavobolja"]),
    ("R51", "Headache", ["headache", "glavobolja"]),
    ("G47.0", "Disorders of initiating and maintaining sleep [insomnias]", ["insomnia", "nesanica"]),
    ("F32.9", "Depressive episode, unspecified", ["depression", "depressive", "depresija"]),
    ("F41.9", "Anxiety disorder, unspecified", ["anxiety", "anksioznost", "strepnja"]),
    ("M54.5", "Low back pain", ["low back pain", "back pain", "lumbago", "bol u leđima", "lumbalni bol"]),
    ("M17.9", "Gonarthrosis, unspecified", ["knee osteoarthritis", "gonarthrosis", "gonartroza"]),
    ("M79.1", "Myalgia", ["myalgia", "muscle pain", "bol u mišićima", "mijalgija"]),
    ("N39.0", "Urinary tract infection, site not specified", ["urinary tract infection", "uti", "cystitis", "dysuria", "urinarna infekcija", "cistitis", "peckanje pri mokrenju"]),
    ("N18.9", "Chronic kidney disease, unspecified", ["chronic kidney disease", "ckd", "hronična bolest bubrega", "bubrežna insuficijencija"]),
    ("K21.9", "Gastro-oesophageal reflux disease without oesophagitis", ["gerd", "reflux", "heartburn", "refluks", "gorušica"]),
    ("K29.7", "Gastritis, unspecified", ["gastritis"]),
    ("K35.8", "Acute appendicitis, other and unspecified", ["appendicitis", "apendicitis", "upala slepog creva"]),
    ("K80.2", "Calculus of gallbladder without cholecystitis", ["gallstones", "cholelithiasis", "kamen u žuči", "holelitijaza"]),
    ("A09", "Diarrhoea and gastroenteritis of presumed infectious origin", ["gastroenteritis", "diarrhea", "diarrhoea", "proliv", "dijareja", "gastroenteritis"]),
    ("R10.4", "Other and unspecified abdominal pain", ["abdominal pain", "stomach pain", "bol u stomaku", "abdominalni bol"]),
    ("R50.9", "Fever, unspecified", ["fever", "pyrexia", "temperatura", "groznica", "povišena temperatura"]),
    ("R05", "Cough", ["cough", "kašalj"]),
    ("R07.4", "Chest pain, unspecified", ["chest pain", "bol u grudima"]),
    ("R06.0", "Dyspnoea", ["shortness of breath", "dyspnea", "dyspnoea", "otežano disanje", "nedostatak vazduha", "gušenje"]),
    ("R42", "Dizziness and giddiness", ["dizziness", "vertigo", "vrtoglavica"]),
    ("H66.9", "Otitis media, unspecified", ["otitis media", "ear infection", "upala uha", "otitis"]),
    ("H10.9", "Conjunctivitis, unspecified", ["conjunctivitis", "pink eye", "konjunktivitis", "upala oka"]),
    ("L30.9", "Dermatitis, unspecified", ["dermatitis", "eczema", "ekcem", "osip"]),
    ("T78.4", "Allergy, unspecified", ["allergy", "allergic reaction", "alergija", "alergijska reakcija"]),
    ("S93.4", "Sprain and strain of ankle", ["ankle sprain", "sprained ankle", "uganuće skočnog zgloba", "uganuće"]),
    ("Z00.0", "General medical examination", ["check-up", "checkup", "general examination", "sistematski pregled", "preventivni pregled"]),
    ("Z23", "Need for immunization against single bacterial diseases", ["vaccination", "immunization", "vakcinacija", "vakcina"]),
    ("Z34.9", "Supervision of normal pregnancy, unspecified", ["pregnancy", "prenatal", "trudnoća"]),
]

# ------------------------------------------------------------------ drug classes
DRUG_CLASSES = {
    "nsaid": ["ibuprofen", "diclofenac", "naproxen", "ketoprofen", "meloxicam", "indomethacin", "aspirin", "acetylsalicylic"],
    "anticoagulant": ["warfarin", "acenocoumarol", "rivaroxaban", "apixaban", "dabigatran", "heparin", "enoxaparin"],
    "antiplatelet": ["clopidogrel", "aspirin", "acetylsalicylic", "ticagrelor"],
    "ace_inhibitor": ["enalapril", "lisinopril", "ramipril", "perindopril", "captopril"],
    "arb": ["losartan", "valsartan", "irbesartan", "telmisartan", "candesartan"],
    "potassium_sparing": ["spironolactone", "eplerenone", "amiloride"],
    "potassium": ["potassium chloride", "kcl", "kalijum"],
    "beta_blocker": ["metoprolol", "bisoprolol", "atenolol", "carvedilol", "nebivolol", "propranolol"],
    "non_dhp_ccb": ["verapamil", "diltiazem"],
    "nitrate": ["nitroglycerin", "glyceryl trinitrate", "isosorbide"],
    "pde5": ["sildenafil", "tadalafil", "vardenafil"],
    "statin": ["atorvastatin", "simvastatin", "rosuvastatin", "pravastatin", "lovastatin"],
    "macrolide": ["clarithromycin", "erythromycin", "azithromycin"],
    "strong_cyp3a4_inhibitor": ["clarithromycin", "itraconazole", "ketoconazole", "ritonavir"],
    "ssri": ["sertraline", "fluoxetine", "escitalopram", "citalopram", "paroxetine"],
    "maoi": ["phenelzine", "selegiline", "moclobemide", "tranylcypromine"],
    "opioid": ["tramadol", "morphine", "codeine", "oxycodone", "fentanyl", "tapentadol"],
    "benzodiazepine": ["diazepam", "alprazolam", "bromazepam", "lorazepam", "clonazepam", "midazolam"],
    "penicillin": ["amoxicillin", "ampicillin", "penicillin", "co-amoxiclav", "amoxicillin/clavulanate", "phenoxymethylpenicillin"],
    "cephalosporin": ["cefalexin", "cephalexin", "cefuroxime", "ceftriaxone", "cefixime", "cefazolin"],
    "sulfonamide": ["sulfamethoxazole", "co-trimoxazole", "trimethoprim/sulfamethoxazole"],
    "fluoroquinolone": ["ciprofloxacin", "levofloxacin", "moxifloxacin"],
    "ppi": ["omeprazole", "pantoprazole", "esomeprazole", "lansoprazole"],
    "biguanide": ["metformin"],
    "sulfonylurea": ["glibenclamide", "glyburide", "gliclazide", "glimepiride"],
    "thyroid": ["levothyroxine"],
    "antiarrhythmic_amiodarone": ["amiodarone"],
    "digoxin": ["digoxin"],
    "lithium": ["lithium"],
    "methotrexate": ["methotrexate"],
    "trimethoprim": ["trimethoprim", "co-trimoxazole"],
    "loop_or_thiazide": ["furosemide", "hydrochlorothiazide", "indapamide", "torasemide"],
}

# (class_or_drug_a, class_or_drug_b, severity, message)
INTERACTIONS = [
    ("anticoagulant", "nsaid", "major", "Increased bleeding risk. Avoid or add gastroprotection and monitor."),
    ("anticoagulant", "antiplatelet", "major", "Additive bleeding risk. Confirm indication for combined therapy."),
    ("warfarin", "antiarrhythmic_amiodarone", "major", "Amiodarone increases INR. Reduce warfarin dose and monitor INR closely."),
    ("warfarin", "macrolide", "major", "Macrolides can raise INR. Monitor INR."),
    ("warfarin", "fluoroquinolone", "major", "Fluoroquinolones can raise INR. Monitor INR."),
    ("warfarin", "metronidazole", "major", "Metronidazole markedly increases INR."),
    ("warfarin", "fluconazole", "major", "Fluconazole markedly increases INR."),
    ("pde5", "nitrate", "contraindicated", "Risk of severe hypotension. Do not combine."),
    ("simvastatin", "strong_cyp3a4_inhibitor", "contraindicated", "Risk of myopathy/rhabdomyolysis."),
    ("statin", "macrolide", "moderate", "Increased statin exposure (myopathy risk), especially with clarithromycin/erythromycin."),
    ("ssri", "maoi", "contraindicated", "Risk of serotonin syndrome."),
    ("ssri", "tramadol", "major", "Serotonin syndrome and seizure risk."),
    ("ssri", "nsaid", "moderate", "Increased GI bleeding risk; consider PPI."),
    ("opioid", "benzodiazepine", "major", "Profound sedation and respiratory depression."),
    ("ace_inhibitor", "potassium_sparing", "major", "Hyperkalaemia risk. Monitor potassium and renal function."),
    ("arb", "potassium_sparing", "major", "Hyperkalaemia risk. Monitor potassium and renal function."),
    ("ace_inhibitor", "potassium", "major", "Hyperkalaemia risk."),
    ("ace_inhibitor", "arb", "major", "Dual RAAS blockade: hyperkalaemia, hypotension, renal impairment."),
    ("ace_inhibitor", "nsaid", "moderate", "Reduced antihypertensive effect and risk of acute kidney injury."),
    ("beta_blocker", "non_dhp_ccb", "major", "Bradycardia and AV block risk."),
    ("digoxin", "antiarrhythmic_amiodarone", "major", "Amiodarone raises digoxin levels. Halve digoxin dose and monitor."),
    ("lithium", "nsaid", "major", "NSAIDs increase lithium levels (toxicity)."),
    ("lithium", "ace_inhibitor", "major", "ACE inhibitors increase lithium levels."),
    ("lithium", "loop_or_thiazide", "major", "Diuretics increase lithium levels."),
    ("methotrexate", "trimethoprim", "major", "Bone-marrow suppression risk."),
    ("clopidogrel", "omeprazole", "moderate", "Omeprazole/esomeprazole reduce clopidogrel activation; prefer pantoprazole."),
    ("clopidogrel", "esomeprazole", "moderate", "Esomeprazole reduces clopidogrel activation; prefer pantoprazole."),
    ("levothyroxine", "calcium", "minor", "Separate administration by 4 hours (reduced absorption)."),
    ("levothyroxine", "iron", "minor", "Separate administration by 4 hours (reduced absorption)."),
    ("fluoroquinolone", "tizanidine", "contraindicated", "Ciprofloxacin greatly increases tizanidine levels."),
]

# allergy keyword -> (classes contraindicated, classes cautioned)
ALLERGY_RULES = {
    "penicillin": (["penicillin"], ["cephalosporin"]),
    "amoxicillin": (["penicillin"], ["cephalosporin"]),
    "cephalosporin": (["cephalosporin"], ["penicillin"]),
    "sulfa": (["sulfonamide"], []),
    "sulfonamide": (["sulfonamide"], []),
    "nsaid": (["nsaid"], []),
    "aspirin": (["nsaid"], []),
    "ibuprofen": (["nsaid"], []),
    "macrolide": (["macrolide"], []),
    "quinolone": (["fluoroquinolone"], []),
    "opioid": (["opioid"], []),
    "codeine": (["opioid"], []),
}

# Potentially inappropriate medications in older adults (AGS Beers Criteria, abbreviated)
BEERS = {
    "benzodiazepine": "Increased risk of cognitive impairment, falls and fractures in older adults.",
    "sulfonylurea": "Long-acting sulfonylureas (e.g. glibenclamide) cause prolonged hypoglycaemia in older adults.",
    "amitriptyline": "Strongly anticholinergic; sedation and orthostatic hypotension.",
    "diphenhydramine": "Strongly anticholinergic; confusion, constipation, urinary retention.",
    "zolpidem": "Falls, fractures and delirium risk.",
    "nsaid": "Avoid chronic use: GI bleeding and renal risk (unless gastroprotected and no alternative).",
}

# ------------------------------------------------------------------ triage
TRIAGE_LEVELS = {
    1: ("Resuscitation", "Immediate", 0),
    2: ("Emergent", "Within 10 minutes", 10),
    3: ("Urgent", "Within 30 minutes", 30),
    4: ("Less urgent", "Within 60 minutes", 60),
    5: ("Non-urgent", "Within 120 minutes", 120),
}

TRIAGE_RULES = [
    (1, ["cardiac arrest", "not breathing", "unresponsive", "unconscious", "no pulse", "ne diše", "bez svesti", "srčani zastoj"]),
    (1, ["seizing", "status epilepticus", "active seizure", "konvulzije u toku"]),
    (2, ["chest pain", "chest pressure", "bol u grudima", "pritisak u grudima"]),
    (2, ["facial droop", "slurred speech", "one-sided weakness", "hemiparesis", "stroke", "iskrivljeno lice", "otežan govor", "slabost jedne strane", "moždani udar"]),
    (2, ["severe shortness of breath", "can't breathe", "cannot breathe", "gušenje", "ne može da diše"]),
    (2, ["anaphylaxis", "throat swelling", "swollen tongue", "anafilaksa", "otok grla", "otok jezika"]),
    (2, ["suicidal", "suicide", "self-harm", "kill myself", "samoubist", "samopovređ"]),
    (2, ["severe bleeding", "vomiting blood", "coughing blood", "jako krvarenje", "povraćanje krvi", "iskašljavanje krvi"]),
    (2, ["worst headache", "thunderclap", "najjača glavobolja"]),
    (2, ["confusion", "altered mental", "disoriented", "konfuzan", "dezorijentisan"]),
    (2, ["stiff neck and fever", "neck stiffness", "ukočen vrat"]),
    (2, ["pregnant bleeding", "bleeding in pregnancy", "krvarenje u trudnoći"]),
    (3, ["abdominal pain", "bol u stomaku", "stomach pain"]),
    (3, ["shortness of breath", "dyspnea", "otežano disanje"]),
    (3, ["high fever", "visoka temperatura"]),
    (3, ["vomiting", "povraćanje", "dehydrat", "dehidrat"]),
    (3, ["fracture", "broken", "prelom"]),
    (3, ["palpitations", "lupanje srca"]),
    (4, ["sore throat", "earache", "ear pain", "grlobolja", "bol u uhu", "urinary", "dysuria", "peckanje", "rash", "osip", "sprain", "uganuće", "cough", "kašalj", "fever", "temperatura"]),
    (5, ["prescription refill", "repeat prescription", "certificate", "check-up", "checkup", "recept", "uverenje", "kontrola", "sistematski"]),
]

# ------------------------------------------------------------------ symptom -> differential diagnoses
DIFFERENTIALS = [
    (["chest pain", "bol u grudima"], [("I21.9", "Acute coronary syndrome"), ("I20.9", "Angina pectoris"),
                                        ("I26.9", "Pulmonary embolism"), ("K21.9", "GERD"), ("M94.0", "Costochondritis")]),
    (["headache", "glavobolja"], [("G44.2", "Tension-type headache"), ("G43.9", "Migraine"), ("J32.9", "Sinusitis"),
                                   ("I10", "Hypertension"), ("G03.9", "Meningitis (if fever/neck stiffness)")]),
    (["cough", "kašalj"], [("J06.9", "Upper respiratory infection"), ("J20.9", "Acute bronchitis"), ("J18.9", "Pneumonia"),
                           ("J45.9", "Asthma"), ("K21.9", "GERD-related cough")]),
    (["fever", "temperatura", "groznica"], [("J11.1", "Influenza"), ("U07.1", "COVID-19"), ("N39.0", "Urinary tract infection"),
                                            ("J18.9", "Pneumonia")]),
    (["sore throat", "grlobolja"], [("J02.9", "Viral pharyngitis"), ("J03.9", "Tonsillitis (streptococcal?)"),
                                    ("B27.9", "Infectious mononucleosis")]),
    (["shortness of breath", "dyspnea", "otežano disanje"], [("J45.9", "Asthma"), ("J44.9", "COPD exacerbation"),
                                                              ("I50.9", "Heart failure"), ("J18.9", "Pneumonia"), ("I26.9", "Pulmonary embolism")]),
    (["abdominal pain", "bol u stomaku", "stomach pain"], [("K29.7", "Gastritis"), ("A09", "Gastroenteritis"),
                                                            ("K35.8", "Appendicitis"), ("K81.0", "Acute cholecystitis"), ("N20.0", "Renal colic")]),
    (["dysuria", "burning urination", "peckanje pri mokrenju", "učestalo mokrenje"], [("N39.0", "Urinary tract infection"),
                                                                                       ("N30.0", "Acute cystitis"), ("N34.1", "Urethritis")]),
    (["fatigue", "tiredness", "umor", "malaksalost"], [("D64.9", "Anaemia"), ("E03.9", "Hypothyroidism"), ("F32.9", "Depression"),
                                                       ("E11.9", "Diabetes mellitus"), ("G47.3", "Sleep apnoea")]),
    (["dizziness", "vertigo", "vrtoglavica"], [("H81.1", "Benign paroxysmal positional vertigo"), ("I95.9", "Hypotension"),
                                               ("D64.9", "Anaemia"), ("I48.9", "Arrhythmia")]),
    (["thirst", "polyuria", "žeđ", "često mokrenje"], [("E11.9", "Type 2 diabetes mellitus"), ("E23.2", "Diabetes insipidus")]),
    (["palpitations", "lupanje srca"], [("I48.9", "Atrial fibrillation"), ("E05.9", "Hyperthyroidism"), ("F41.9", "Anxiety"),
                                        ("D64.9", "Anaemia")]),
    (["back pain", "bol u leđima"], [("M54.5", "Mechanical low back pain"), ("M51.1", "Lumbar disc disorder with radiculopathy"),
                                      ("N20.0", "Renal colic")]),
    (["rash", "osip"], [("L30.9", "Dermatitis"), ("T78.4", "Allergic reaction"), ("B01.9", "Varicella"), ("L50.9", "Urticaria")]),
]

# ------------------------------------------------------------------ lab interpretation (by test code)
LAB_RULES = {
    "GLU": {"H": "Hyperglycaemia. If fasting ≥7.0 mmol/L on two occasions, diabetes is likely; check HbA1c.",
            "L": "Hypoglycaemia. Review insulin/sulfonylurea use and symptoms.",
            "HH": "Critical hyperglycaemia. Assess for DKA/HHS urgently.", "LL": "Critical hypoglycaemia. Treat immediately."},
    "HBA1C": {"H": "HbA1c above normal: 5.7–6.4% suggests prediabetes, ≥6.5% is consistent with diabetes."},
    "HGB": {"L": "Low haemoglobin (anaemia). Check MCV, ferritin, B12/folate.", "LL": "Critical anaemia. Consider transfusion assessment.",
            "H": "Raised haemoglobin. Consider dehydration, smoking or polycythaemia."},
    "WBC": {"H": "Leukocytosis. Consider infection, inflammation or steroid use.", "L": "Leukopenia. Review medications and viral illness.",
            "HH": "Marked leukocytosis. Exclude haematological malignancy.", "LL": "Severe leukopenia. Infection risk; urgent review."},
    "PLT": {"L": "Thrombocytopenia. Bleeding risk; review heparin, alcohol, viral causes.", "LL": "Critical thrombocytopenia.",
            "H": "Thrombocytosis. Often reactive (infection, iron deficiency)."},
    "CRP": {"H": "Raised CRP indicates inflammation/infection. Correlate clinically."},
    "CREA": {"H": "Raised creatinine. Assess eGFR, hydration, nephrotoxic drugs (NSAIDs, ACEi/ARB, metformin dosing).",
             "HH": "Severely raised creatinine. Assess for acute kidney injury urgently."},
    "UREA": {"H": "Raised urea. Consider dehydration, renal impairment or GI bleeding."},
    "K": {"H": "Hyperkalaemia. Repeat to exclude haemolysis; review ACEi/ARB/spironolactone.", "HH": "Critical hyperkalaemia. ECG and urgent treatment.",
          "L": "Hypokalaemia. Review diuretics, GI losses.", "LL": "Critical hypokalaemia. Arrhythmia risk."},
    "NA": {"L": "Hyponatraemia. Review diuretics, SSRIs, fluid status.", "LL": "Critical hyponatraemia. Neurological risk.",
           "H": "Hypernatraemia. Usually water deficit."},
    "TSH": {"H": "Raised TSH suggests hypothyroidism. Check free T4.", "L": "Low TSH suggests hyperthyroidism. Check free T4/T3."},
    "LDL": {"H": "Raised LDL cholesterol. Calculate cardiovascular risk (SCORE2) and consider statin therapy."},
    "CHOL": {"H": "Raised total cholesterol. Review lipid profile and cardiovascular risk."},
    "ALT": {"H": "Raised ALT suggests hepatocellular injury. Review alcohol, medications (statins, paracetamol), hepatitis serology."},
    "TROP": {"H": "Raised troponin. Myocardial injury; repeat serially and correlate with ECG.",
             "HH": "Markedly raised troponin. Treat as acute coronary syndrome until proven otherwise."},
    "FERR": {"L": "Low ferritin confirms iron deficiency. Investigate cause (GI, menstrual losses).",
             "H": "Raised ferritin. Inflammation, liver disease or iron overload."},
}

# ------------------------------------------------------------------ patient messages
MESSAGES = {
    "reminder": {
        "en": "Dear {first_name}, this is a reminder of your appointment with {doctor} on {date} at {time}. To cancel or reschedule, call {clinic_phone}. {clinic}",
        "sr-Latn": "Poštovani/a {first_name}, podsećamo Vas na zakazan termin kod {doctor} dana {date} u {time}. Za otkazivanje ili promenu termina pozovite {clinic_phone}. {clinic}",
    },
    "follow_up": {
        "en": "Dear {first_name}, how are you feeling after your visit? Please book a follow-up appointment within {days} days. {clinic}",
        "sr-Latn": "Poštovani/a {first_name}, kako se osećate nakon pregleda? Molimo Vas da zakažete kontrolni pregled u narednih {days} dana. {clinic}",
    },
    "lab_ready": {
        "en": "Dear {first_name}, your laboratory results are ready. Please book a consultation with your doctor to discuss them. {clinic}",
        "sr-Latn": "Poštovani/a {first_name}, Vaši laboratorijski rezultati su spremni. Molimo Vas da zakažete razgovor sa lekarom. {clinic}",
    },
    "recall": {
        "en": "Dear {first_name}, it is time for your regular check-up. Please book an appointment by calling {clinic_phone}. {clinic}",
        "sr-Latn": "Poštovani/a {first_name}, vreme je za Vaš redovni kontrolni pregled. Zakažite termin pozivom na {clinic_phone}. {clinic}",
    },
    "no_show": {
        "en": "Dear {first_name}, we missed you at your appointment today. Please call {clinic_phone} to book a new time. {clinic}",
        "sr-Latn": "Poštovani/a {first_name}, propustili ste današnji termin. Pozovite {clinic_phone} da zakažemo novi. {clinic}",
    },
    "payment_due": {
        "en": "Dear {first_name}, invoice {invoice} for {amount} is now due. Thank you. {clinic}",
        "sr-Latn": "Poštovani/a {first_name}, račun {invoice} na iznos od {amount} je dospeo za plaćanje. Hvala. {clinic}",
    },
}

# ------------------------------------------------------------------ Serbian Latin -> Cyrillic
_DIGRAPHS = {"dž": "џ", "Dž": "Џ", "DŽ": "Џ", "lj": "љ", "Lj": "Љ", "LJ": "Љ", "nj": "њ", "Nj": "Њ", "NJ": "Њ"}
_SINGLE = dict(zip(
    "abvgdđežzijklmnoprstćufhcčšABVGDĐEŽZIJKLMNOPRSTĆUFHCČŠ",
    "абвгдђежзијклмнопрстћуфхцчшАБВГДЂЕЖЗИЈКЛМНОПРСТЋУФХЦЧШ",
))
_SINGLE.update({"x": "кс", "X": "Кс"})  # foreign letters, e.g. "Klinexa" -> "Клинекса"


def _translit_plain(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        pair = text[i:i + 2]
        if pair in _DIGRAPHS:
            out.append(_DIGRAPHS[pair])
            i += 2
        else:
            out.append(_SINGLE.get(text[i], text[i]))
            i += 1
    return "".join(out)


def latin_to_cyrillic(text: str) -> str:
    """Transliterate Serbian Latin to Cyrillic, leaving {placeholders} untouched."""
    parts = re.split(r"(\{[^}]*\})", text)
    return "".join(p if p.startswith("{") else _translit_plain(p) for p in parts)


# ------------------------------------------------------------------ helpers
def normalize(text: str) -> str:
    return " " + re.sub(r"\s+", " ", (text or "").lower()) + " "


def drug_classes(drug: str) -> set[str]:
    d = drug.lower().strip()
    found = {d.split()[0]} if d else set()
    for cls, members in DRUG_CLASSES.items():
        if any(m in d for m in members):
            found.add(cls)
    # individual molecule names are also matchable
    for members in DRUG_CLASSES.values():
        for m in members:
            if m in d:
                found.add(m)
    return found
