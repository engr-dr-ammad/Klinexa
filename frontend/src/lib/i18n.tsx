import { createContext, ReactNode, useContext, useState } from "react";

export type Lang = "en" | "sr-Latn" | "sr-Cyrl";

const SR: Record<string, string> = {
  Dashboard: "Kontrolna tabla",
  Patients: "Pacijenti",
  Appointments: "Termini",
  Clinical: "Klinika",
  Encounters: "Pregledi",
  Laboratory: "Laboratorija",
  Pharmacy: "Apoteka",
  Billing: "Naplata",
  CRM: "CRM",
  "AI Agents": "AI agenti",
  Copilot: "Kopilot",
  Staff: "Osoblje",
  Compliance: "Usklađenost",
  "Sign out": "Odjava",
  "Sign in": "Prijava",
  Email: "E-pošta",
  Password: "Lozinka",
  Search: "Pretraga",
  "New patient": "Novi pacijent",
  "New appointment": "Novi termin",
  "New encounter": "Novi pregled",
  "New order": "Novi nalog",
  "New invoice": "Nova faktura",
  Save: "Sačuvaj",
  Cancel: "Otkaži",
  Create: "Kreiraj",
  Run: "Pokreni",
  Approve: "Odobri",
  Reject: "Odbij",
  Status: "Status",
  Patient: "Pacijent",
  Doctor: "Lekar",
  Date: "Datum",
  Time: "Vreme",
  Type: "Tip",
  Reason: "Razlog",
  Total: "Ukupno",
  Paid: "Plaćeno",
  Actions: "Akcije",
  Name: "Ime",
  "First name": "Ime",
  "Last name": "Prezime",
  "Date of birth": "Datum rođenja",
  Sex: "Pol",
  Phone: "Telefon",
  City: "Grad",
  Allergies: "Alergije",
  "Chronic conditions": "Hronične bolesti",
  "Current medications": "Trenutna terapija",
  Insurance: "Osiguranje",
  Timeline: "Hronologija",
  Age: "Godine",
  "Patients total": "Ukupno pacijenata",
  "Appointments today": "Termina danas",
  "No-show rate (30d)": "Neodazivanje (30d)",
  "Revenue this month": "Prihod ovog meseca",
  Outstanding: "Nenaplaćeno",
  "Pending labs": "Analize na čekanju",
  "Critical labs": "Kritični nalazi",
  "Low stock": "Niske zalihe",
  "Open tasks": "Otvoreni zadaci",
  "AI pending review": "AI čeka odobrenje",
  "Revenue, last 14 days": "Prihod, poslednjih 14 dana",
  "Appointments, next 7 days": "Termini, narednih 7 dana",
  "Top diagnoses (90 days)": "Najčešće dijagnoze (90 dana)",
  "Ask Klinexa": "Pitajte Klinexa",
  "Smart support for doctors": "Pametna podrška za lekare",
  Medications: "Lekovi",
  Stock: "Zalihe",
  Prescriptions: "Recepti",
  Dispense: "Izdaj",
  Results: "Rezultati",
  Verify: "Verifikuj",
  Tasks: "Zadaci",
  Communications: "Komunikacija",
  Campaigns: "Kampanje",
  Send: "Pošalji",
  "Audit log": "Revizioni trag",
  "Data requests": "Zahtevi za podatke",
  Export: "Izvoz",
  Anonymize: "Anonimizuj",
  Users: "Korisnici",
  Shifts: "Smene",
  Role: "Uloga",
  Issue: "Izdaj fakturu",
  "Record payment": "Evidentiraj uplatu",
  Diagnoses: "Dijagnoze",
  Vitals: "Vitalni parametri",
  Sign: "Potpiši",
  "Run history": "Istorija pokretanja",
  "Proposed actions": "Predložene akcije",
  "Loading…": "Učitavanje…",
  "No data": "Nema podataka",
  Language: "Jezik",
};

const DIGRAPHS: Record<string, string> = { dž: "џ", Dž: "Џ", DŽ: "Џ", lj: "љ", Lj: "Љ", LJ: "Љ", nj: "њ", Nj: "Њ", NJ: "Њ" };
const LAT = "abvgdđežzijklmnoprstćufhcčšABVGDĐEŽZIJKLMNOPRSTĆUFHCČŠ";
const CYR = "абвгдђежзијклмнопрстћуфхцчшАБВГДЂЕЖЗИЈКЛМНОПРСТЋУФХЦЧШ";

export function toCyrillic(text: string): string {
  let out = "";
  for (let i = 0; i < text.length; i++) {
    const pair = text.slice(i, i + 2);
    if (DIGRAPHS[pair]) {
      out += DIGRAPHS[pair];
      i++;
      continue;
    }
    if (text[i] === "x" || text[i] === "X") {
      out += text[i] === "x" ? "кс" : "Кс";
      continue;
    }
    const idx = LAT.indexOf(text[i]);
    out += idx >= 0 ? CYR[idx] : text[i];
  }
  return out;
}

interface I18nCtx {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: string) => string;
}

const Ctx = createContext<I18nCtx>({ lang: "en", setLang: () => {}, t: (k) => k });

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem("klinexa_lang");
    if (saved === "en" || saved === "sr-Latn" || saved === "sr-Cyrl") return saved;
  } catch {
    /* ignore */
  }
  return "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);
  const setLang = (l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem("klinexa_lang", l);
    } catch {
      /* ignore */
    }
  };
  const t = (key: string) => {
    if (lang === "en") return key;
    const sr = SR[key];
    if (!sr) return key;
    return lang === "sr-Cyrl" ? toCyrillic(sr) : sr;
  };
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
