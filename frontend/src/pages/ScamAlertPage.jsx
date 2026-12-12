import React, { useState } from "react";
import { AlertTriangle, ShieldAlert, ShieldCheck } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../services/api";

export default function ScamAlertPage() {
  const { language } = useApp();
  const [content, setContent] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleAnalyze = async (e) => {
    e.preventDefault();
    if (!content.trim()) return;
    setLoading(true);
    try {
      const res = await api.scamCheck(content, language);
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 space-y-6">
      <div className="rounded-3xl bg-white p-6 sm:p-8 border border-slate-200 shadow-sm">
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-primary-900">
          <ShieldAlert className="h-7 w-7 text-red-600" />
          Government Scheme Scam Alert
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Paste any suspicious WhatsApp message, SMS, or website link here. SchemeSaathi inspects it statically without opening or executing the link.
        </p>

        <form onSubmit={handleAnalyze} className="mt-5 space-y-4">
          <textarea
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Example: Congratulations! Pay ₹199 registration fee and share Aadhaar OTP at http://pmkisan-free-bonus.xyz to get ₹6000 immediately..."
            className="w-full rounded-2xl border border-slate-300 p-4 text-sm"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded-xl bg-primary-700 px-6 py-3 text-sm font-bold text-white hover:bg-primary-800"
          >
            {loading ? "Analyzing..." : "Check Message / Link Safely"}
          </button>
        </form>

        {result && (
          <div className="mt-6 space-y-4 rounded-2xl border border-slate-200 bg-slate-50 p-5">
            <div className="flex items-center justify-between">
              <div className="text-lg font-extrabold text-slate-900">{result.risk_level}</div>
              <span className="rounded-full bg-slate-200 px-3 py-1 text-xs font-bold">
                Risk Score: {result.risk_score}/100
              </span>
            </div>

            {result.warnings?.length > 0 && (
              <div className="space-y-2">
                {result.warnings.map((w, idx) => (
                  <div key={idx} className="flex items-start gap-2 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-900">
                    <AlertTriangle className="h-4 w-4 shrink-0 text-red-600 mt-0.5" />
                    <span>{w.message}</span>
                  </div>
                ))}
              </div>
            )}

            <div>
              <h3 className="text-sm font-bold text-primary-900">Safe Next Steps</h3>
              <ul className="mt-2 space-y-1 text-xs text-slate-700 list-disc pl-5">
                {result.safe_next_steps?.map((s, idx) => (
                  <li key={idx}>{s}</li>
                ))}
              </ul>
            </div>

            <div className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
              <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{result.disclaimer}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
