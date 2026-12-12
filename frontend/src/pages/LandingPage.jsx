import React from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Award,
  CheckCircle2,
  FileSearch,
  Globe,
  HeartHandshake,
  Mic,
  ShieldAlert,
  Smartphone,
  Sparkles,
  Users,
} from "lucide-react";
import { useApp } from "../context/AppContext";

export default function LandingPage() {
  const { language, setLanguage, wasAutoDetected, t, setOtpModalOpen, sessionType } = useApp();
  const navigate = useNavigate();

  const features = [
    {
      icon: Mic,
      title: language === "kn" ? "ಧ್ವನಿ-ಮೊದಲ AI ನೋಂದಣಿ" : "Voice-First AI Registration",
      desc:
        language === "kn"
          ? "ಕನ್ನಡ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಮಾತನಾಡಿ; AI ನಿಮ್ಮ ಪ್ರೊಫೈಲ್ ಅನ್ನು ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಭರ್ತಿ ಮಾಡುತ್ತದೆ."
          : "Speak naturally in Kannada or English; AI asks one question at a time and fills your profile.",
    },
    {
      icon: CheckCircle2,
      title: language === "kn" ? "30 ದೃಢೀಕೃತ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು" : "30 Verified Govt Schemes",
      desc:
        language === "kn"
          ? "20 ಕೇಂದ್ರ ಮತ್ತು 10 ಕರ್ನಾಟಕ ಸರ್ಕಾರದ ಅಧಿಕೃತ ಯೋಜನೆಗಳ ನಿಖರ ಅರ್ಹತಾ ಪರಿಶೀಲನೆ."
          : "Deterministic eligibility matching across 20 Central & 10 Karnataka verified welfare schemes.",
    },
    {
      icon: FileSearch,
      title: language === "kn" ? "ದಾಖಲೆ OCR ಮತ್ತು ಅವಧಿ ಪರಿಶೀಲನೆ" : "Document OCR & Expiry Checker",
      desc:
        language === "kn"
          ? "ಕ್ಯಾಮೆರಾ, ಗ್ಯಾಲರಿ ಅಥವಾ PDF ಮೂಲಕ ದಾಖಲೆ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ ಮತ್ತು ಅವಧಿ ಮುಗಿದಿದೆಯೇ ಪರಿಶೀಲಿಸಿ."
          : "Upload via Camera, Gallery, or PDF to extract text, check expiry dates, and verify readiness.",
    },
    {
      icon: ShieldAlert,
      title: language === "kn" ? "ಸರ್ಕಾರಿ ಯೋಜನೆ ವಂಚನೆ ಎಚ್ಚರಿಕೆ" : "Scam Alert & Deadline Guardian",
      desc:
        language === "kn"
          ? "ಅನಧಿಕೃತ ಲಿಂಕ್ ಮತ್ತು ನಕಲಿ OTP ಸಂದೇಶಗಳನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಪರೀಕ್ಷಿಸಿ."
          : "Check suspicious messages or links safely and track verified application deadlines.",
    },
  ];

  const steps = [
    {
      num: "1",
      title: language === "kn" ? "ಭಾಷೆ ಆಯ್ಕೆ ಮಾಡಿ" : "Auto Language & Start",
      desc:
        language === "kn"
          ? "ಕನ್ನಡ ಅಥವಾ English ಆಯ್ಕೆ ಮಾಡಿ; ಲಾಗಿನ್ ಅಗತ್ಯವಿಲ್ಲದೆ ಪ್ರಾರಂಭಿಸಿ."
          : "Opens directly without login in detected Kannada or English.",
    },
    {
      num: "2",
      title: language === "kn" ? "AI ಜೊತೆ ಮಾತನಾಡಿ" : "Speak with AI Assistant",
      desc:
        language === "kn"
          ? "ನಿಮ್ಮ ಹೆಸರು, ವಯಸ್ಸು, ವೃತ್ತಿ ಮತ್ತು ವಿಳಾಸವನ್ನು ಧ್ವನಿ ಅಥವಾ ಟೈಪ್ ಮೂಲಕ ತಿಳಿಸಿ."
          : "Answer simple spoken questions one by one, then review & confirm read-back.",
    },
    {
      num: "3",
      title: language === "kn" ? "ಸ್ವಯಂಚಾಲಿತ ಯೋಜನೆ ಪಟ್ಟಿ" : "Automatic Scheme Results",
      desc:
        language === "kn"
          ? "ದೃಢೀಕರಣದ ನಂತರ ನಿಮಗೆ ಅರ್ಹವಾದ ಯೋಜನೆಗಳು ಮತ್ತು ದಾಖಲೆ ಪಟ್ಟಿ ತಕ್ಷಣ ತೆರೆಯುತ್ತದೆ."
          : "Automatically redirects to matching Central & Karnataka schemes with checklists.",
    },
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Hero */}
      <section className="bg-gradient-to-br from-primary-900 via-primary-800 to-primary-700 text-white">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:py-16">
          {/* Auto language detection banner + Manual switch */}
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/10 px-4 py-2.5 backdrop-blur">
            <div className="flex items-center gap-2 text-xs sm:text-sm text-primary-100">
              <Globe className="h-4 w-4 text-secondary-400" />
              <span>
                {wasAutoDetected ? `${t.lang.autoDetected}: ` : `${t.lang.switchLabel}: `}
                <strong className="text-white">{language === "kn" ? "ಕನ್ನಡ (Kannada)" : "English"}</strong>
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setLanguage("en")}
                className={`rounded-lg px-3 py-1 text-xs font-bold ${
                  language === "en" ? "bg-white text-primary-900" : "bg-primary-900/60 text-white"
                }`}
              >
                English
              </button>
              <button
                type="button"
                onClick={() => setLanguage("kn")}
                className={`rounded-lg px-3 py-1 text-xs font-bold ${
                  language === "kn" ? "bg-white text-primary-900" : "bg-primary-900/60 text-white"
                }`}
              >
                ಕನ್ನಡ
              </button>
            </div>
          </div>

          <div className="grid items-center gap-10 lg:grid-cols-2">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-secondary-600/90 px-3.5 py-1 text-xs font-bold uppercase tracking-wide text-white">
                <Sparkles className="h-3.5 w-3.5" />
                {t.landing.heroBadge}
              </span>
              <h1 className="mt-4 text-4xl font-extrabold tracking-tight sm:text-5xl">
                {t.appName}
              </h1>
              <p className="mt-3 text-xl font-medium text-primary-100">{t.tagline}</p>
              <p className="mt-4 text-sm leading-relaxed text-primary-100/90 sm:text-base">
                {t.landing.aboutText}
              </p>

              {/* Primary Accessible CTAs */}
              <div className="mt-8 flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={() => navigate("/discover", { state: { autoStartVoice: true } })}
                  className="flex items-center gap-2.5 rounded-2xl bg-secondary-600 px-6 py-4 text-lg font-extrabold text-white shadow-lg transition hover:bg-secondary-700"
                >
                  {t.landing.getStarted}
                  <ArrowRight className="h-5 w-5" />
                </button>

                <button
                  type="button"
                  onClick={() => navigate("/discover", { state: { autoStartVoice: true, startMic: true } })}
                  className="voice-pulse flex items-center gap-2.5 rounded-2xl bg-white px-6 py-4 text-lg font-extrabold text-primary-900 shadow-lg transition hover:bg-primary-50"
                >
                  <Mic className="h-6 w-6 text-secondary-700" />
                  {t.landing.speakNow}
                </button>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                {sessionType !== "citizen" && (
                  <button
                    type="button"
                    onClick={() => setOtpModalOpen(true)}
                    className="flex items-center gap-2 rounded-xl border border-white/40 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/20"
                  >
                    <Smartphone className="h-4 w-4" />
                    {t.auth.loginOtp}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => navigate("/schemes")}
                  className="rounded-xl border border-white/30 px-4 py-2.5 text-sm font-semibold text-primary-100 hover:bg-white/10"
                >
                  {t.landing.browseSchemes}
                </button>
              </div>
              <p className="mt-3 text-xs text-primary-100/80">{t.auth.optionalNote}</p>
            </div>

            {/* Quick Summary Card */}
            <div className="rounded-3xl bg-white p-6 text-slate-900 shadow-2xl">
              <div className="flex items-center justify-between border-b pb-4">
                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-secondary-700">
                    {language === "kn" ? "ಪ್ರಮುಖ ನಾಗರಿಕ ಸೇವೆಗಳು" : "Citizen-First Architecture"}
                  </div>
                  <div className="text-xl font-bold text-primary-900">
                    {language === "kn" ? "ಲಾಗಿನ್ ಇಲ್ಲದೆ ತಕ್ಷಣ ಬಳಸಿ" : "Instant Access Without Login"}
                  </div>
                </div>
                <Award className="h-10 w-10 text-primary-700" />
              </div>
              <ul className="mt-4 space-y-3 text-sm text-slate-700">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-secondary-600" />
                  <span>
                    {language === "kn"
                      ? "ಕೇಂದ್ರ (20) ಮತ್ತು ಕರ್ನಾಟಕ (10) ದೃಢೀಕೃತ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು"
                      : "30 verified schemes: 20 Central + 10 Karnataka Government"}
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-secondary-600" />
                  <span>
                    {language === "kn"
                      ? "ಮೊದಲ ಪ್ರಶ್ನೆಯಿಂದಲೇ ಧ್ವನಿ ಮತ್ತು ಪರದೆಯ ಮೇಲೆ ಕನ್ನಡ/English ಮಾರ್ಗದರ್ಶನ"
                      : "First question & every step both displayed AND spoken aloud"}
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-secondary-600" />
                  <span>
                    {language === "kn"
                      ? "ಪ್ರತಿ ಯೋಜನೆಗೆ ಪ್ರತ್ಯೇಕ ದಾಖಲೆ ಪಟ್ಟಿ, OCR ಮತ್ತು ಅವಧಿ ಪರಿಶೀಲನೆ"
                      : "Scheme-specific document checklists with OCR & expiry checking"}
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-secondary-600" />
                  <span>
                    {language === "kn"
                      ? "ಕುಟುಂಬ ಸದಸ್ಯರ ಯೋಜನೆ ಹುಡುಕಾಟ ಮತ್ತು ವಂಚನೆ ಎಚ್ಚರಿಕೆ"
                      : "Family Benefit Finder, Gap Analyzer & Scam Alert"}
                  </span>
                </li>
              </ul>
              <button
                type="button"
                onClick={() => navigate("/assistant")}
                className="mt-6 w-full rounded-xl bg-primary-50 py-3 text-sm font-bold text-primary-800 hover:bg-primary-100"
              >
                {language === "kn" ? "AI ಸಹಾಯಕರೊಂದಿಗೆ ಮಾತನಾಡಿ →" : "Chat Freely with AI Assistant →"}
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* About & Features */}
      <section className="mx-auto max-w-7xl px-4 py-14">
        <div className="text-center max-w-3xl mx-auto">
          <h2 className="text-3xl font-extrabold text-primary-900">{t.landing.featuresTitle}</h2>
          <p className="mt-2 text-slate-600">{t.landing.aboutText}</p>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {features.map((f, i) => {
            const Icon = f.icon;
            return (
              <div key={i} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:shadow-md">
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary-50 text-primary-700">
                  <Icon className="h-6 w-6" />
                </div>
                <h3 className="mt-4 text-lg font-bold text-slate-900">{f.title}</h3>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section className="bg-white border-y border-slate-200 py-14">
        <div className="mx-auto max-w-7xl px-4">
          <h2 className="text-center text-3xl font-extrabold text-primary-900">{t.landing.howItWorksTitle}</h2>
          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {steps.map((s) => (
              <div key={s.num} className="rounded-2xl bg-slate-50 p-6 border border-slate-200">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-secondary-700 text-lg font-extrabold text-white">
                  {s.num}
                </div>
                <h3 className="mt-4 text-lg font-bold text-slate-900">{s.title}</h3>
                <p className="mt-2 text-sm text-slate-600">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Social Impact */}
      <section className="mx-auto max-w-7xl px-4 py-14">
        <div className="rounded-3xl bg-gradient-to-r from-secondary-800 to-secondary-700 p-8 text-white sm:p-12">
          <div className="grid items-center gap-8 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <div className="flex items-center gap-2 text-secondary-100 font-bold text-sm uppercase">
                <HeartHandshake className="h-5 w-5" />
                {t.landing.impactTitle}
              </div>
              <h2 className="mt-2 text-3xl font-extrabold">
                {language === "kn"
                  ? "ರೈತರು, ವಿದ್ಯಾರ್ಥಿಗಳು, ಹಿರಿಯ ನಾಗರಿಕರು ಮತ್ತು ಗ್ರಾಮೀಣ ಕುಟುಂಬಗಳಿಗಾಗಿ"
                  : "Designed for Farmers, Students, Seniors & Rural Citizens"}
              </h2>
              <p className="mt-3 text-secondary-50 text-sm sm:text-base">
                {language === "kn"
                  ? "ಕಡಿಮೆ ಡಿಜಿಟಲ್ ಸಾಕ್ಷರತೆ ಹೊಂದಿರುವ ನಾಗರಿಕರೂ ಸಹ ದೊಡ್ಡ ಬಟನ್‌ಗಳು, ಧ್ವನಿ ಮಾರ್ಗದರ್ಶನ ಮತ್ತು ಸರಳ ಕನ್ನಡ ವಿವರಗಳೊಂದಿಗೆ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳ ಪ್ರಯೋಜನ ಪಡೆಯಬಹುದು."
                  : "Large accessible buttons, voice-first guidance, Kannada + English clarity, and zero forced sign-ups ensure every citizen can discover rightful welfare benefits."}
              </p>
            </div>
            <div className="flex flex-col gap-3 rounded-2xl bg-white/10 p-5">
              <div className="flex items-center gap-3">
                <Users className="h-7 w-7 text-secondary-100" />
                <div>
                  <div className="text-2xl font-extrabold">30</div>
                  <div className="text-xs text-secondary-100">Official Seeded Schemes</div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => navigate("/discover", { state: { autoStartVoice: true } })}
                className="mt-2 rounded-xl bg-white py-3 font-bold text-secondary-900 hover:bg-secondary-50"
              >
                {t.landing.getStarted}
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
